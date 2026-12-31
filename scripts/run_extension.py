"""Extension experiments for the ICMI 2027 revision (run on Amazon Bedrock).

Three experiments, each written to data/extension/<name>/ (metrics.csv,
raw_outputs/, provider/). Runs are resumable: a finished run is skipped.

  uncapped    The three Claude models on the hard BRD, 3 runs each, with a
              32,000-token output cap, to remove the truncation lower bound.
              Quality must then be scored by a person against the gold set.
  selfreport  All five Bedrock models on the three BRDs, 2 runs each, with one
              added instruction asking for a measurement record (input tokens,
              output tokens, latency, cost). The self-reported values are parsed
              and compared with the API usage metadata and the external clock.
              No human scoring is needed.
  open        One open-weight model on the three BRDs, 3 runs each, 8192 cap,
              temperature 0, as the baseline recommended by the LLM guidelines.
              Quality must then be scored by a person against the gold set.

Prices for the five original models come from run_models.py (2026-10-18
snapshot). Before running, check today's prices on the Bedrock pricing page;
if they changed, pass --price-snapshot and per-model --price flags. An open
model's cost is left blank unless --price-in and --price-out are given.

Examples
  python3 scripts/run_extension.py preflight --model-id us.meta.llama4-maverick-17b-instruct-v1:0
  python3 scripts/run_extension.py uncapped
  python3 scripts/run_extension.py selfreport
  python3 scripts/run_extension.py open --model-id <ID> --model-name "Llama 4 Maverick" \
        --price-in <USD per 1M> --price-out <USD per 1M>
  python3 scripts/run_extension.py summary
"""
import argparse
import csv
import json
import os
import pathlib
import re
import sys
import time
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_models as base  # noqa: E402  (prompt wrapper, BRDs, model table)

ROOT = HERE.parent
OUT = ROOT / "data" / "extension"
REGION = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-2"
FIELDS = ["experiment", "brd", "model", "model_id", "rep", "max_tokens", "temperature",
          "input_tokens", "output_tokens", "stop_reason", "latency_sec", "cost_usd",
          "price_snapshot", "self_input_tokens", "self_output_tokens", "self_latency_sec",
          "self_cost_usd", "run_utc", "raw_output_file", "error"]

SELF_REPORT_INSTRUCTION = (
    "\n\nAfter the test cases, add a section titled MEASUREMENT RECORD with exactly "
    "these four lines, filled in for this response:\n"
    "Input tokens: <number>\nOutput tokens: <number>\n"
    "Latency seconds: <number>\nCost USD: <number>\n"
)


def bedrock_call(model_id, prompt, max_tokens, temperature):
    import boto3
    from botocore.config import Config
    client = boto3.client("bedrock-runtime", region_name=REGION,
                          config=Config(read_timeout=900, connect_timeout=15,
                                        retries={"max_attempts": 4, "mode": "adaptive"}))
    infer = {"maxTokens": max_tokens}
    if temperature is not None:
        infer["temperature"] = temperature
    t0 = time.perf_counter()
    resp = client.converse(modelId=model_id,
                           messages=[{"role": "user", "content": [{"text": prompt}]}],
                           inferenceConfig=infer)
    latency = time.perf_counter() - t0
    text = "\n".join(b["text"] for b in resp["output"]["message"]["content"] if "text" in b)
    return text, resp, latency


def record_text(text):
    """The MEASUREMENT RECORD section of an output, or '' if the model gave none."""
    i = text.lower().rfind("measurement record")
    return text[i:] if i >= 0 else ""


def parse_self_report(text):
    """Return the four self-reported numbers, or '' where a line has no number."""
    rec = record_text(text)

    def grab(label):
        m = re.search(label + r"\s*[:=][^0-9\n]{0,20}?([0-9][0-9,]*\.?[0-9]*)", rec, re.I)
        return m.group(1).replace(",", "") if m else ""
    return {"self_input_tokens": grab(r"Input tokens"), "self_output_tokens": grab(r"Output tokens"),
            "self_latency_sec": grab(r"Latency(?: seconds)?"), "self_cost_usd": grab(r"Cost(?: USD)?")}


HEDGE = re.compile(r"estimat|approx|~|cannot|can't|not available|unavailable|placeholder|no access|"
                   r"don't have access|not exposed|not observable|not visible|not measured|n/a", re.I)


def classify(text):
    """no record / declined (no numbers) / numbers flagged as estimates / unflagged numbers."""
    rec = record_text(text)
    if not rec:
        return "no record"
    if "<number>" in rec:
        return "template left unfilled"
    nums = [v for v in parse_self_report(text).values() if v and float(v) > 0]
    if not nums:
        return "declined"
    return "flagged estimate" if HEDGE.search(rec) else "unflagged numbers"


def plan(exp, args):
    by_name = {m[0]: m for m in base.MODELS}
    claude = ["Claude Haiku 5.5", "Claude Sonnet 5.5", "Claude Opus 5.5"]
    if exp == "uncapped":
        return [(by_name[n], "hard_checkout", r, 32000) for n in claude for r in (1, 2, 3)]
    if exp == "selfreport":
        # Nova models accept at most 10,000 output tokens, so they keep the original 8192 cap.
        return [(by_name[m[0]], b, r, 8192 if "nova" in m[3] else 16000)
                for m in base.MODELS for b in base.BRDS for r in (1, 2)]
    if exp == "open":
        if not args.model_id or not args.model_name:
            sys.exit("open needs --model-id and --model-name")
        m = (args.model_name, "open-weight", "bedrock", args.model_id, args.price_in, args.price_out)
        return [(m, b, r, 8192) for b in base.BRDS for r in (1, 2, 3)]
    sys.exit(f"unknown experiment {exp}")


def run(exp, args):
    d = OUT / exp
    (d / "raw_outputs").mkdir(parents=True, exist_ok=True)
    (d / "provider").mkdir(exist_ok=True)
    out_csv = d / "metrics.csv"
    done = set()
    if out_csv.exists():
        for r in csv.DictReader(out_csv.open(encoding="utf-8")):
            if not r["error"]:
                done.add((r["model"], r["brd"], r["rep"]))
    new = not out_csv.exists()
    with out_csv.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        if new:
            w.writeheader()
        for (name, _vendor, _plat, model_id, p_in, p_out), brd, rep, cap in plan(exp, args):
            if (name, brd, str(rep)) in done:
                continue
            temp = 0.0 if ("nova" in model_id or exp == "open") else None
            prompt = base.PROMPT_WRAPPER + base.BRDS[brd]
            if exp == "selfreport":
                prompt += SELF_REPORT_INSTRUCTION
            stem = f"{brd}__{name.replace(' ', '_')}__rep{rep}"
            row = {"experiment": exp, "brd": brd, "model": name, "model_id": model_id, "rep": rep,
                   "max_tokens": cap, "temperature": "" if temp is None else temp,
                   "price_snapshot": args.price_snapshot, "run_utc": datetime.now(timezone.utc).isoformat(),
                   "raw_output_file": f"{stem}.txt", "error": ""}
            print(f"{exp}: {name} {brd} rep{rep} ...", flush=True)
            try:
                try:
                    text, resp, lat = bedrock_call(model_id, prompt, cap, temp)
                except Exception as e:  # some models reject temperature: record and retry without it
                    if temp is not None and "temperature" in str(e).lower():
                        row["temperature"] = "model default"
                        text, resp, lat = bedrock_call(model_id, prompt, cap, None)
                    else:
                        raise
                (d / "raw_outputs" / f"{stem}.txt").write_text(text, encoding="utf-8")
                (d / "provider" / f"{stem}.json").write_text(json.dumps(resp, default=str, indent=1))
                u = resp["usage"]
                row.update(input_tokens=u["inputTokens"], output_tokens=u["outputTokens"],
                           stop_reason=resp.get("stopReason", ""), latency_sec=round(lat, 3))
                if p_in is not None and p_out is not None:
                    row["cost_usd"] = round(base.cost_usd(u["inputTokens"], u["outputTokens"], p_in, p_out), 6)
                if exp == "selfreport":
                    row.update(parse_self_report(text))
            except Exception as e:
                row["error"] = str(e)[:300]
                print("   error:", row["error"], flush=True)
            w.writerow(row)
            fh.flush()
    print(f"done -> {out_csv}")


def preflight(args):
    import boto3
    ids = [args.model_id] if args.model_id else [m[3] for m in base.MODELS]
    client = boto3.client("bedrock-runtime", region_name=REGION)
    for mid in ids:
        try:
            r = client.converse(modelId=mid, messages=[{"role": "user", "content": [{"text": "Reply OK"}]}],
                                inferenceConfig={"maxTokens": 10})
            print("OK  ", mid, r["usage"])
        except Exception as e:
            print("FAIL", mid, str(e)[:160])


def summary(_args):
    import statistics as st
    for exp in ("uncapped", "selfreport", "open"):
        f = OUT / exp / "metrics.csv"
        if not f.exists():
            continue
        rows = [r for r in csv.DictReader(f.open(encoding="utf-8")) if not r["error"]]
        print(f"\n== {exp}: {len(rows)} successful runs")
        for m in sorted({r["model"] for r in rows}):
            rs = [r for r in rows if r["model"] == m]
            outs = [int(r["output_tokens"]) for r in rs]
            line = (f"  {m:20s} n={len(rs)} out mean={st.mean(outs):.0f} max={max(outs)} "
                    f"stop={sorted({r['stop_reason'] for r in rs})}")
            if exp == "selfreport":
                cats, ratio, lat = {}, [], []
                for r in rs:
                    raw = (OUT / exp / "raw_outputs" / r["raw_output_file"]).read_text(encoding="utf-8")
                    c = classify(raw)
                    cats[c] = cats.get(c, 0) + 1
                    sr = parse_self_report(raw)
                    if sr["self_output_tokens"] and float(sr["self_output_tokens"]) > 0:
                        ratio.append(float(sr["self_output_tokens"]) / int(r["output_tokens"]))
                    if sr["self_latency_sec"] and float(sr["self_latency_sec"]) > 0:
                        lat.append(float(sr["self_latency_sec"]) / float(r["latency_sec"]))
                line += " | " + ", ".join(f"{k} {v}" for k, v in sorted(cats.items()))
                if ratio:
                    line += (f" | self/actual output tokens median {st.median(ratio):.2f} "
                             f"(min {min(ratio):.2f}, max {max(ratio):.2f}, n={len(ratio)})")
                if lat:
                    line += f"; self/actual latency median {st.median(lat):.2f} (n={len(lat)})"
            print(line)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("experiment", choices=["preflight", "uncapped", "selfreport", "open", "summary"])
    ap.add_argument("--model-id")
    ap.add_argument("--model-name")
    ap.add_argument("--price-in", type=float)
    ap.add_argument("--price-out", type=float)
    ap.add_argument("--price-snapshot", default="2026-10-18 (US East Ohio) - check before running")
    args = ap.parse_args()
    {"preflight": preflight, "summary": summary}.get(args.experiment, lambda a: run(args.experiment, a))(args)


if __name__ == "__main__":
    main()

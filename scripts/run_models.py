#!/usr/bin/env python3
"""
Multi-vendor LLM harness for the Cost-vs-Quality study (Part 1).

Calls each configured model with the IDENTICAL prompt (wrapper + BRD),
records raw output, token counts, latency, and computed cost per call.

Design goals:
- Same input to every model (fair comparison).
- No fabricated numbers: cost = real token counts x the price you enter.
- Reproducible: prompts + prices live in config, outputs saved verbatim.

VERIFY on run day: each model's exact ID and published price per 1M tokens,
from the vendor's own pricing page. Fill PRICES below with that day's numbers
and set PRICE_SNAPSHOT_DATE. Do NOT guess prices.

Vendors / SDKs required:
- Anthropic Claude + Amazon Nova -> Amazon Bedrock (boto3, bedrock-runtime, Converse API)
- OpenAI GPT -> openai SDK
- Google Gemini -> google-generativeai SDK

Credentials come from each vendor's standard env/credential chain:
- Bedrock: your AWS credentials (profile/role with bedrock:InvokeModel)
- OpenAI:  OPENAI_API_KEY
- Google:  GOOGLE_API_KEY
"""

import csv
import json
import os
import pathlib
import time
from datetime import datetime, timezone

# ----------------------------------------------------------------------------
# CONFIG -- EDIT THESE ON RUN DAY (verify every ID and price at the source)
# ----------------------------------------------------------------------------

PRICE_SNAPSHOT_DATE = "2026-10-18 (US East Ohio; Claude = Geo cross-region tier; Nova = On-Demand)"

OUTPUT_DIR = pathlib.Path(os.environ.get("KIROCREW_SCRATCH", ".")) / "costquality_runs"

REPETITIONS = 3          # K -- repeats per (model, BRD) for variance
TEMPERATURE = 0.0        # deterministic-ish; keep identical across models

# Bedrock region. Reads AWS_REGION / AWS_DEFAULT_REGION if exported, else falls
# back to this default. The us.* inference profiles used below are US-region.
# Set this to whatever region you ran the list-inference-profiles check against.
AWS_REGION = (os.environ.get("AWS_REGION")
              or os.environ.get("AWS_DEFAULT_REGION")
              or "us-east-2")

# Prices are USD per 1,000,000 tokens. VERIFY each on the vendor pricing page.
# "platform" is recorded so the paper can state the serving-platform split.
#
# Bedrock model IDs below are INFERENCE-PROFILE ids (us.*), verified ACTIVE on
# the account via `aws bedrock list-inference-profiles` on 2026-10-18. The current
# Claude/Nova models are invoked via the us.* profile, NOT the bare model id.
#
# Prices stay None until you read them from the Bedrock pricing page on run day:
# https://aws.amazon.com/bedrock/pricing/  -> cost_usd is left BLANK, never guessed.
MODELS = [
    # name,                vendor,      platform,  inference-profile id (VERIFIED ACTIVE),  in_price, out_price
    ("Claude Opus 5.5",   "Anthropic", "bedrock", "us.anthropic.claude-opus-5-5",   4.4, 22.0),
    ("Claude Sonnet 5.5", "Anthropic", "bedrock", "us.anthropic.claude-sonnet-5-5", 2.2, 11.0),
    ("Claude Haiku 5.5",  "Anthropic", "bedrock", "us.anthropic.claude-haiku-5-5",  0.11, 0.55),
    ("Amazon Nova Pro",   "Amazon",    "bedrock", "us.amazon.nova-pro-v1:0",        0.8, 3.2),
    ("Amazon Nova Micro", "Amazon",    "bedrock", "us.amazon.nova-micro-v1:0",      0.035, 0.14),
    # --- API-based models: enable these rows only once you have the keys set. ---
    # GPT-6 was already run MANUALLY via the ChatGPT web UI (quality captured,
    # cost not measurable) -- see costquality_manual/raw_outputs/. Enable this row
    # only if you get an OpenAI API key for real token/cost data.
    # ("GPT-6",           "OpenAI",    "openai",  "FILL openai model id",  None, None),
    # ("Gemini flagship", "Google",    "google",  "FILL gemini model id",  None, None),
]
# -> replace each None in_price/out_price with the real USD-per-1M numbers on run day.

# The fixed prompt wrapper (MUST match ai_testing_part1_generic_BRD.md exactly).
PROMPT_WRAPPER = (
    "You are a QA engineer. Read the business requirements document (BRD) below "
    "and generate a set of UI test cases for the described feature. For each test "
    "case provide: a unique ID, a title, preconditions, numbered steps, and the "
    "expected result. Cover positive flows, negative/validation flows, and edge "
    "cases. Output the test cases only, as a structured list.\n\n"
)

# BRDs are loaded automatically from the markdown file below so the text sent to
# every model is byte-identical to the file (no copy-paste drift). The loader
# extracts each "# BRD N -- ..." section up to the next "---\n---" separator.
BRD_FILE = pathlib.Path(__file__).resolve().parent.parent / "inputs" / "brds.md"

BRD_SECTIONS = [
    ("easy_contact_form",    "# BRD 1"),
    ("medium_password_reset", "# BRD 2"),
    ("hard_checkout",        "# BRD 3"),
]


def load_brds():
    """Parse the three BRD bodies from BRD_FILE keyed by run name."""
    text = BRD_FILE.read_text(encoding="utf-8")
    brds = {}
    for key, header in BRD_SECTIONS:
        start = text.find(header)
        if start == -1:
            raise RuntimeError(f"BRD header not found in {BRD_FILE.name}: {header!r}")
        # body ends at the first "---\n---" separator after the header
        end = text.find("---\n---", start)
        body = text[start:end if end != -1 else len(text)].strip()
        brds[key] = body
    return brds


BRDS = load_brds()

MAX_OUTPUT_TOKENS = 8192   # raised from 4096: Claude 5.x extended-thinking models
                           # spend output budget on reasoning and were truncated at
                           # 4096 (every Claude row hit the cap exactly). 8192 lets
                           # them finish so no model is unfairly cut off. Keep identical
                           # across models for a fair comparison.


# ----------------------------------------------------------------------------
# Per-vendor call functions. Each returns (text, input_tokens, output_tokens).
# ----------------------------------------------------------------------------

def call_bedrock(model_id, prompt):
    import boto3
    from botocore.config import Config
    # Opus with extended thinking at 8192 output tokens can exceed botocore's
    # default 60s read timeout. Raise it and add retries so a slow (not failed)
    # call does not error out. This does not change what is measured -- latency is
    # still the real wall-clock of the successful call.
    cfg = Config(read_timeout=300, connect_timeout=15,
                 retries={"max_attempts": 3, "mode": "adaptive"})
    client = boto3.client("bedrock-runtime", region_name=AWS_REGION, config=cfg)
    # Extended-thinking Claude models (Opus/Sonnet/Haiku 5.x) REJECT `temperature`
    # (ValidationException "temperature is deprecated for this model"). Nova accepts
    # it. So send temperature only to models that take it. This is recorded in the
    # paper's method: temperature fixed at 0 where settable, model-default otherwise.
    infer = {"maxTokens": MAX_OUTPUT_TOKENS}
    if "nova" in model_id:
        infer["temperature"] = TEMPERATURE
    resp = client.converse(
        modelId=model_id,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig=infer,
    )
    # A thinking-enabled model can lead with a non-text (reasoning) block, so take
    # the FIRST block that actually carries text rather than content[0] blindly.
    blocks = resp["output"]["message"]["content"]
    text = next((b["text"] for b in blocks if "text" in b), "")
    usage = resp["usage"]
    return text, usage["inputTokens"], usage["outputTokens"]


def call_openai(model_id, prompt):
    from openai import OpenAI
    client = OpenAI()
    resp = client.chat.completions.create(
        model=model_id,
        messages=[{"role": "user", "content": prompt}],
        temperature=TEMPERATURE,
        max_tokens=MAX_OUTPUT_TOKENS,
    )
    text = resp.choices[0].message.content
    return text, resp.usage.prompt_tokens, resp.usage.completion_tokens


def call_google(model_id, prompt):
    import google.generativeai as genai
    genai.configure(api_key=os.environ["GOOGLE_API_KEY"])
    model = genai.GenerativeModel(model_id)
    resp = model.generate_content(
        prompt,
        generation_config={"temperature": TEMPERATURE, "max_output_tokens": MAX_OUTPUT_TOKENS},
    )
    text = resp.text
    um = resp.usage_metadata
    return text, um.prompt_token_count, um.candidates_token_count


DISPATCH = {"bedrock": call_bedrock, "openai": call_openai, "google": call_google}


# ----------------------------------------------------------------------------
# Runner
# ----------------------------------------------------------------------------

def cost_usd(in_tok, out_tok, in_price_per_m, out_price_per_m):
    return (in_tok / 1_000_000) * in_price_per_m + (out_tok / 1_000_000) * out_price_per_m


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    raw_dir = OUTPUT_DIR / "raw_outputs"
    raw_dir.mkdir(exist_ok=True)
    rows = []

    for brd_name, brd_text in BRDS.items():
        prompt = PROMPT_WRAPPER + brd_text
        for (name, vendor, platform, model_id, in_price, out_price) in MODELS:
            for rep in range(1, REPETITIONS + 1):
                print(f"[{brd_name}] {name} rep {rep} ...", flush=True)
                try:
                    t0 = time.perf_counter()
                    text, in_tok, out_tok = DISPATCH[platform](model_id, prompt)
                    latency = time.perf_counter() - t0
                except Exception as e:            # record the failure, keep going
                    print(f"  ERROR: {e}", flush=True)
                    rows.append({
                        "brd": brd_name, "model": name, "vendor": vendor,
                        "platform": platform, "rep": rep, "error": str(e),
                    })
                    continue

                if in_price is None or out_price is None:
                    usd = ""   # prices not filled yet -- leave blank, do NOT invent
                else:
                    usd = round(cost_usd(in_tok, out_tok, in_price, out_price), 6)

                # save raw output verbatim (strip model name at SCORING time, not here)
                safe = f"{brd_name}__{name.replace(' ', '_')}__rep{rep}.txt"
                (raw_dir / safe).write_text(text, encoding="utf-8")

                rows.append({
                    "brd": brd_name, "model": name, "vendor": vendor,
                    "platform": platform, "rep": rep,
                    "input_tokens": in_tok, "output_tokens": out_tok,
                    "latency_sec": round(latency, 3), "cost_usd": usd,
                    "price_snapshot_date": PRICE_SNAPSHOT_DATE,
                    "raw_output_file": safe, "error": "",
                })

    # write the metrics table
    out_csv = OUTPUT_DIR / "metrics.csv"
    fields = ["brd", "model", "vendor", "platform", "rep", "input_tokens",
              "output_tokens", "latency_sec", "cost_usd", "price_snapshot_date",
              "raw_output_file", "error"]
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})

    (OUTPUT_DIR / "run_meta.json").write_text(json.dumps({
        "run_utc": datetime.now(timezone.utc).isoformat(),
        "repetitions": REPETITIONS, "temperature": TEMPERATURE,
        "price_snapshot_date": PRICE_SNAPSHOT_DATE,
        "models": [m[0] for m in MODELS], "brds": list(BRDS.keys()),
    }, indent=2), encoding="utf-8")

    print(f"\nDone. Metrics -> {out_csv}\nRaw outputs -> {raw_dir}")


if __name__ == "__main__":
    main()

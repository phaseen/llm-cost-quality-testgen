"""Summarise the blind human quality scores (unblinds them with the key files).

Reads data/extension/scoring_*/score_sheet.csv and KEY_do_not_open.csv and
prints, per model, task and condition: runs, edge cases found (mean %),
coverage (mean %), correctness (pooled %), and the mean cost per run.
Also prints the AI-assistant scores recorded in October 2026 next to the
human ones, for the comparison reported in the paper.

Usage: python3 scripts/human_scores.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXT = ROOT / "data" / "extension"
SHEETS = {
    "scoring_original_hard": "cap 8192",
    "scoring_original_easy_medium_web": "cap 8192",
    "scoring_uncapped": "cap 32000",
    "scoring_open": "cap 8192",
}
METRICS = [ROOT / "data" / "bedrock_runs" / "metrics.csv", EXT / "uncapped" / "metrics.csv",
           EXT / "open" / "metrics.csv"]
# Edge-case scores (%) produced by the AI assistant in October 2026, one per model and task.
AI_OCT = {
    "Amazon Nova Micro": (75, 71, 69), "Amazon Nova Pro": (75, 86, 54),
    "Claude Haiku 5.5": (100, 100, 100), "Claude Sonnet 5.5": (100, 100, 100),
    "Claude Opus 5.5": (100, 100, 85), "GPT-6": (100, 100, 100), "Gemini": (75, 86, 100),
}
TASKS = ["easy_contact_form", "medium_password_reset", "hard_checkout"]


def load_scores():
    rows = []
    for sheet, cond in SHEETS.items():
        d = EXT / sheet
        key = {r["blind_id"]: r["file"].split("/")[-1] for r in csv.DictReader(open(d / "KEY_do_not_open.csv"))}
        for r in csv.DictReader(open(d / "score_sheet.csv", encoding="utf-8-sig")):
            brd, model, _rep = key[r["blind_id"]][:-4].split("__")
            rows.append(dict(r, model=model.replace("_", " "), brd=brd, cond=cond))
    return rows


def load_costs():
    cost = defaultdict(list)
    for f in METRICS:
        for r in csv.DictReader(open(f, encoding="utf-8")):
            if r.get("error") or not r.get("cost_usd"):
                continue
            cond = "cap 32000" if f.parent.name == "uncapped" else "cap 8192"
            cost[(r["model"], r["brd"], cond)].append(float(r["cost_usd"]))
    return cost


def main():
    rows, cost = load_scores(), load_costs()
    groups = defaultdict(list)
    for r in rows:
        groups[(r["model"], r["brd"], r["cond"])].append(r)
    print(f"{'model':18s} {'task':6s} {'condition':9s} runs edge%  cov%  corr%  cost/run")
    for (m, b, c), rs in sorted(groups.items()):
        edge = st.mean(int(r["edge_cases_found"]) for r in rs) / int(rs[0]["edge_cases_total"])
        cov = st.mean(int(r["req_areas_covered"]) for r in rs) / int(rs[0]["req_areas_total"])
        corr = sum(int(r["correct_cases"]) for r in rs) / max(1, sum(int(r["mapped_cases"]) for r in rs))
        cs = cost.get((m, b, c))
        print(f"{m:18s} {b[:6]:6s} {c:9s} {len(rs):4d} {100 * edge:5.0f} {100 * cov:5.0f} {100 * corr:6.0f}  "
              + (f"{st.mean(cs):.5f}" if cs else "n/a"))
    print("\nAI-assistant (Oct 2026) vs human edge-case score, cap 8192, E/M/H:")
    for m, ai in AI_OCT.items():
        hum = []
        for b in TASKS:
            rs = groups.get((m, b, "cap 8192"), [])
            hum.append(round(100 * st.mean(int(r["edge_cases_found"]) for r in rs) / int(rs[0]["edge_cases_total"])) if rs else None)
        print(f"  {m:18s} AI {ai}  human {tuple(hum)}  diff {tuple(a - h for a, h in zip(ai, hum))}")


if __name__ == "__main__":
    main()

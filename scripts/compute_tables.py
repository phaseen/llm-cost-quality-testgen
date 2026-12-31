"""Recompute the numbers reported in the paper from data/bedrock_runs/metrics.csv.

Prints: the cost check against the price table, per-model and per-tier
mean (SD) of tokens, cost and latency (Table IV), runs at the token cap,
per-model means and coefficients of variation (Table V and Sec. IV-D),
the tokenizer ratio (Sec. IV-C) and cost per identified edge case (Table VII).

Usage: python3 scripts/compute_tables.py
"""
import csv
import pathlib
import statistics as st
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
METRICS = ROOT / "data" / "bedrock_runs" / "metrics.csv"
CAP = 8192
TIERS = ["easy_contact_form", "medium_password_reset", "hard_checkout"]
# USD per 1M tokens (input, output), Amazon Bedrock, US East Ohio, 2026-10-18.
PRICES = {
    "Claude Opus 5.5": (4.40, 22.00),
    "Claude Sonnet 5.5": (2.20, 11.00),
    "Claude Haiku 5.5": (0.11, 0.55),
    "Amazon Nova Pro": (0.80, 3.20),
    "Amazon Nova Micro": (0.035, 0.14),
}
# Tagged edge cases per tier, and edge cases identified per model and tier
# (from the blind scoring reported in Table V of the paper).
TAGGED = (4, 7, 13)
IDENTIFIED = {
    "Amazon Nova Micro": (3, 5, 9),
    "Amazon Nova Pro": (3, 6, 7),
    "Claude Haiku 5.5": (4, 7, 13),
    "Claude Sonnet 5.5": (4, 7, 13),
    "Claude Opus 5.5": (4, 7, 11),
}


def main():
    rows = list(csv.DictReader(METRICS.open(encoding="utf-8")))
    mismatches = 0
    for r in rows:
        p_in, p_out = PRICES[r["model"]]
        expected = int(r["input_tokens"]) * p_in / 1e6 + int(r["output_tokens"]) * p_out / 1e6
        if abs(expected - float(r["cost_usd"])) > 1e-5:
            mismatches += 1
    print(f"{len(rows)} runs; cost mismatches against the price table: {mismatches}")
    print(f"total spend: ${sum(float(r['cost_usd']) for r in rows):.2f}\n")

    by_cell = defaultdict(list)
    by_model = defaultdict(list)
    for r in rows:
        by_cell[(r["model"], r["brd"])].append(r)
        by_model[r["model"]].append(r)

    def col(rs, key, cast=float):
        return [cast(r[key]) for r in rs]

    print("Table IV: mean (SD) per model and tier")
    for model in PRICES:
        for tier in TIERS:
            rs = by_cell[(model, tier)]
            out, cost, lat = col(rs, "output_tokens", int), col(rs, "cost_usd"), col(rs, "latency_sec")
            print(f"  {model:18s} {tier[0].upper()} in={rs[0]['input_tokens']:>5} "
                  f"out={st.mean(out):7.0f} ({st.stdev(out):5.0f}) "
                  f"cost={st.mean(cost):.5f} ({st.stdev(cost):.5f}) "
                  f"lat={st.mean(lat):6.1f} ({st.stdev(lat):5.1f}) cap={sum(o >= CAP for o in out)}")

    print("\nPer model over nine runs (Table V, Sec. IV-D)")
    means = {}
    for model, rs in by_model.items():
        cost, lat, out = col(rs, "cost_usd"), col(rs, "latency_sec"), col(rs, "output_tokens", int)
        means[model] = st.mean(cost)
        print(f"  {model:18s} cost={st.mean(cost):.5f} out={st.mean(out):.0f} lat={st.mean(lat):.1f}s "
              f"CV(out)={st.stdev(out) / st.mean(out):.2f} CV(lat)={st.stdev(lat) / st.mean(lat):.2f}")
    print(f"  cost range: {max(means.values()) / min(means.values()):.0f}x")

    claude = {t: int(by_cell[('Claude Haiku 5.5', t)][0]['input_tokens']) for t in TIERS}
    nova = {t: int(by_cell[('Amazon Nova Micro', t)][0]['input_tokens']) for t in TIERS}
    print("\nTokenizer ratio (Claude / Nova input tokens): "
          + ", ".join(f"{claude[t] / nova[t]:.2f}" for t in TIERS))

    print("\nTable VII: cost per identified edge case")
    for model, found in IDENTIFIED.items():
        cells = []
        for tier, n in zip(TIERS, found):
            cells.append(f"{st.mean(col(by_cell[(model, tier)], 'cost_usd')) / n:.6f} ({n})")
        print(f"  {model:18s} " + "  ".join(cells))


if __name__ == "__main__":
    main()

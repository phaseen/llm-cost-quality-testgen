"""Draw Fig. 1 (measurement pipeline) and Fig. 3 (truncation) of the paper.

Fig. 3(b) is computed from data/bedrock_runs/metrics.csv. Fig. 3(a) shows the
first run at a 4096-token cap, which is not part of the released 45-run
dataset: every Claude run returned exactly 4096 output tokens and the Nova
runs ended between 800 and 2,200 tokens, as stated in the paper.

Usage: python3 scripts/make_figures.py OUT_DIR
"""
import csv
import pathlib
import statistics as st
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
METRICS = ROOT / "data" / "bedrock_runs" / "metrics.csv"
MODELS = ["Amazon Nova Micro", "Amazon Nova Pro", "Claude Haiku 5.5", "Claude Sonnet 5.5", "Claude Opus 5.5"]
LABELS = ["Nova\nMicro", "Nova\nPro", "Haiku", "Sonnet", "Opus"]
COLORS = ["#2b7bd6", "#e8683a", "#1aae78", "#eaa000", "#e57aa3"]
plt.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"],
                     "mathtext.fontset": "stix", "font.size": 13})


def fig_truncation(out):
    rows = list(csv.DictReader(METRICS.open(encoding="utf-8")))
    mean_out = [st.mean(int(r["output_tokens"]) for r in rows if r["model"] == m) for m in MODELS]
    fig, (a, b) = plt.subplots(1, 2, figsize=(8.0, 4.2), sharey=True)
    x = range(len(MODELS))
    for i in range(2):
        a.bar(i, 1400, bottom=800, color="white", edgecolor=COLORS[i], hatch="//", linewidth=1.8, width=0.62)
    for i in range(2, 5):
        a.bar(i, 4096, color=COLORS[i], width=0.62)
    a.text(0.5, 2350, "800 to 2,200", ha="center", fontsize=12)
    a.axhline(4096, ls="--", color="black", lw=1.6)
    a.text(-0.4, 4300, "cap 4096", fontsize=12)
    a.set_title("(a) First run, cap 4096", fontsize=13)
    b.bar(x, mean_out, color=COLORS, width=0.62)
    for i, v in enumerate(mean_out):
        b.text(i, v + 150, f"{v / 1000:.1f}k", ha="center", fontsize=11)
    b.axhline(8192, ls="--", color="black", lw=1.6)
    b.text(-0.4, 8400, "cap 8192", fontsize=12)
    b.set_title("(b) 45 runs, cap 8192 (mean)", fontsize=13)
    a.set_ylabel("Output tokens per run")
    for ax in (a, b):
        ax.set_xticks(list(x))
        ax.set_xticklabels(LABELS, fontsize=11)
        ax.set_ylim(0, 9300)
        ax.spines[["top", "right"]].set_visible(False)
        ax.yaxis.grid(True, color="#dddddd")
        ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out / "fig3.png", dpi=200)
    plt.close(fig)


def box(ax, x, y, w, h, text, shade=False, dashed=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.015",
                                facecolor="#e6e6e6" if shade else "white", edgecolor="#555555",
                                linewidth=1.2, linestyle="--" if dashed else "-"))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=10.5,
            color="#555555" if dashed else "black")


def arrow(ax, x, y0, y1):
    ax.annotate("", xy=(x, y1), xytext=(x, y0), arrowprops=dict(arrowstyle="->", color="#444444", lw=1.1))


def fig_pipeline(out):
    fig, ax = plt.subplots(figsize=(6.4, 5.6))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    L, R, W, H = 0.02, 0.52, 0.46, 0.095
    box(ax, 0.02, 0.89, 0.96, H, "3 synthetic BRDs (easy, medium, hard) + fixed wrapper\n= byte-identical prompt to every model", shade=True)
    rows = [
        ("Amazon Bedrock (Converse API)\n5 models, Python script, 3 runs each", "Consumer web interfaces\nGPT-6, Gemini 2.5 Flash, 1 run", False, False),
        ("Tokens from API usage metadata;\nlatency from external clock", "Latency by stopwatch;\nno usage metadata", False, True),
        ("Cost = tokens x dated price\n(blank if price missing)", "Self-reported tokens, latency,\ncost: discarded", False, "dash"),
        ("Check: output tokens = cap?\nflag truncated run", "Cost not measurable:\nquality-only cross-check", False, "dash"),
    ]
    y = 0.75
    for lt, rt, _, kind in rows:
        box(ax, L, y, W, H, lt)
        box(ax, R, y, W, H, rt, shade=(kind is True), dashed=(kind == "dash"))
        y -= 0.145
    for xc in (L + W / 2, R + W / 2):
        arrow(ax, xc, 0.89, 0.75 + H)
        for k in range(3):
            arrow(ax, xc, 0.75 - k * 0.145, 0.75 - (k + 1) * 0.145 + H)
        arrow(ax, xc, 0.75 - 3 * 0.145, 0.12 + H)
    box(ax, 0.02, 0.12, 0.96, H, "Blind scoring against the gold set: coverage, correctness,\nedge-case score (reported)", shade=True)
    box(ax, 0.02, 0.01, 0.06, 0.05, "", shade=True)
    ax.text(0.10, 0.035, "human step", va="center", fontsize=10)
    box(ax, 0.33, 0.01, 0.06, 0.05, "")
    ax.text(0.41, 0.035, "automated step", va="center", fontsize=10)
    box(ax, 0.66, 0.01, 0.06, 0.05, "", dashed=True)
    ax.text(0.74, 0.035, "not a measurement", va="center", fontsize=10)
    fig.savefig(out / "fig1.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def fig_costquality(out):
    """Hard task: mean cost per run vs human edge-case score (Fig. 2 of the paper)."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import human_scores as hs
    rows, cost = hs.load_scores(), hs.load_costs()
    pts = {}
    for r in rows:
        if r["brd"] != "hard_checkout":
            continue
        pts.setdefault((r["model"], r["cond"]), []).append(int(r["edge_cases_found"]) / 13)
    fig, ax = plt.subplots(figsize=(6.4, 3.9))
    style = {"Amazon Nova Micro": COLORS[0], "Amazon Nova Pro": COLORS[1], "Claude Haiku 5.5": COLORS[2],
             "Claude Sonnet 5.5": COLORS[3], "Claude Opus 5.5": COLORS[4], "gpt-oss-120b": "#6a4fc8",
             "Qwen3 235B": "#555555"}
    short = {"Amazon Nova Micro": "Nova Micro", "Amazon Nova Pro": "Nova Pro", "Claude Haiku 5.5": "Haiku",
             "Claude Sonnet 5.5": "Sonnet", "Claude Opus 5.5": "Opus", "gpt-oss-120b": "gpt-oss-120b",
             "Qwen3 235B": "Qwen3 235B"}
    for (m, c), v in pts.items():
        cs = cost.get((m, "hard_checkout", c))
        if not cs:
            continue
        x, y = st.mean(cs), 100 * st.mean(v)
        capped = c == "cap 8192" and m.startswith("Claude")
        ax.scatter(x, y, s=70, color="white" if capped else style[m], edgecolor=style[m], linewidth=2, zorder=3)
        off = {("gpt-oss-120b", False): (-16, 8), ("Claude Haiku 5.5", False): (4, 8),
               ("Qwen3 235B", False): (-30, -16)}.get((m, capped), (6, -4 if y > 95 else 4))
        ax.annotate(short[m] + (" (8192 cap)" if capped else ""), (x, y), textcoords="offset points",
                    xytext=off, fontsize=10, ha="right" if off[0] < 0 else "left")
    for m in ("Claude Haiku 5.5", "Claude Sonnet 5.5", "Claude Opus 5.5"):
        a, b = cost[(m, "hard_checkout", "cap 8192")], cost[(m, "hard_checkout", "cap 32000")]
        ya = 100 * st.mean(pts[(m, "cap 8192")]); yb = 100 * st.mean(pts[(m, "cap 32000")])
        ax.annotate("", xy=(st.mean(b), yb), xytext=(st.mean(a), ya),
                    arrowprops=dict(arrowstyle="->", color=style[m], lw=1.2, alpha=0.7))
    ax.set_xscale("log")
    ax.set_xlabel("Mean cost per run (USD, log scale)")
    ax.set_ylabel("Edge cases found (%)")
    ax.set_ylim(20, 108)
    ax.spines[["top", "right"]].set_visible(False)
    ax.yaxis.grid(True, color="#dddddd")
    fig.tight_layout()
    fig.savefig(out / "fig2.png", dpi=220)
    plt.close(fig)


def fig_scorer(out):
    """Hard task, 8,192 cap: AI-assistant vs human edge-case score (Fig. 4)."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import human_scores as hs
    rows = hs.load_scores()
    models = ["Amazon Nova Micro", "Amazon Nova Pro", "Claude Haiku 5.5", "Claude Sonnet 5.5", "Claude Opus 5.5",
              "GPT-6", "Gemini"]
    labels = ["Nova\nMicro", "Nova\nPro", "Haiku", "Sonnet", "Opus", "GPT-6", "Gemini"]
    human = []
    for m in models:
        rs = [r for r in rows if r["model"] == m and r["brd"] == "hard_checkout" and r["cond"] == "cap 8192"]
        human.append(100 * st.mean(int(r["edge_cases_found"]) for r in rs) / 13)
    ai = [hs.AI_OCT[m][2] for m in models]
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    x = range(len(models))
    ax.bar([i - 0.2 for i in x], ai, width=0.4, color="#bbbbbb", label="LLM-based assistant")
    ax.bar([i + 0.2 for i in x], human, width=0.4, color="#2b7bd6", label="Human (blind)")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylabel("Hard-task edge cases found (%)")
    ax.set_ylim(0, 110)
    ax.legend(frameon=False, fontsize=10, loc="upper center", bbox_to_anchor=(0.5, 1.14), ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    ax.yaxis.grid(True, color="#dddddd")
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out / "fig4.png", dpi=220)
    plt.close(fig)


if __name__ == "__main__":
    target = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    target.mkdir(parents=True, exist_ok=True)
    fig_truncation(target)
    fig_pipeline(target)
    fig_costquality(target)
    fig_scorer(target)
    print("wrote", target / "fig1.png", "and", target / "fig3.png")

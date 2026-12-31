# Replication package: cost and quality of LLMs for test-case generation

Companion data for "Measuring the Cost and Quality of Large Language Models for
Test-Case Generation: Measurement Pitfalls and Reproducible Evidence"
(IEEE ICMI 2027 submission).

| Path | Content |
|---|---|
| `inputs/brds.md` | The three synthetic business-requirements documents (easy, medium, hard) and the prompt wrapper. |
| `inputs/goldset_rubric.md` | Gold set and scoring rubric (coverage, correctness, tagged edge cases). |
| `scripts/run_models.py` | Measurement script: sends the identical prompt to each Bedrock model, saves raw output, token counts, latency and cost. Prices and settings are the values used in the reported run. |
| `scripts/make_figures.py` | Draws Fig. 1 and Fig. 3 (needs matplotlib). |
| `scripts/run_extension.py` | Extension experiments for the revision: uncapped hard tier, self-reported usage, open-weight baseline. Writes `data/extension/`. |
| `scripts/compute_tables.py` | Recomputes every number in the paper's tables from `metrics.csv` (standard library only): `python3 scripts/compute_tables.py`. |
| `data/bedrock_runs/metrics.csv` | One row per API run (45 runs): tokens, latency, cost, price-snapshot date, raw-output file. |
| `data/bedrock_runs/raw_outputs/` | Verbatim model outputs for every API run. |
| `data/bedrock_runs/run_meta.json` | Run metadata as written by the script. Its `price_snapshot_date` field was not filled in at run time; the snapshot date used is recorded on every row of `metrics.csv` (2026-10-18). |
| `data/webui_runs/raw_outputs/` | Outputs from GPT-6 and Gemini 2.5 Flash collected through their web interfaces (quality only). |

Settings: Amazon Bedrock Converse API, `us.*` cross-region inference profiles,
`maxTokens` 8192, temperature 0 where accepted, 3 repetitions per model and BRD.
Prices are USD per 1M tokens from the Amazon Bedrock pricing page, read on
2026-10-18 (US East Ohio). Every `cost_usd` value in `metrics.csv` equals
input_tokens x input_price + output_tokens x output_price with those prices.

To re-run: `pip install boto3`, configure AWS credentials with Bedrock access,
then `python3 scripts/run_models.py`. Model availability and prices change over
time, so a new run is a replication, not a reproduction of the same numbers.

Code: MIT. Data and documents: CC BY 4.0.

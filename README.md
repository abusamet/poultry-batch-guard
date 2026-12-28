<p align="center"><img src="assets/banner.svg" alt="poultry-batch-guard banner" width="100%"></p>

<h1 align="center">poultry-batch-guard</h1>

<p align="center"><strong>Know your real cost per kilo of broiler and per egg — audited offline from the notebook rows you already keep.</strong></p>

<p align="center">
<img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-yellow.svg">
<img alt="CI" src="https://img.shields.io/badge/CI-GitHub%20Actions-blue.svg">
<img alt="Version" src="https://img.shields.io/badge/version-0.1.0-green.svg">
<img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-blue.svg">
<img alt="PRs Welcome" src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg">
</p>

## Why This Exists

Small broiler and layer farms in Bangladesh still run on paper notebooks and wall charts. Feed is the biggest cost in a batch, yet the three numbers that decide profit — **FCR** (feed conversion ratio), **mortality %**, and **cost per kg / per egg** — are usually worked out after the birds are sold, if at all. Worse, the notebook and the shed quietly disagree: a missing day's row, dead birds never written down, a closing count that does not add up.

`poultry-batch-guard` audits two CSVs you control — one row per batch, one row per batch per day — and reports the economics **and** the record-keeping gaps, fully offline, with no dependencies. It is an arithmetic and record-quality tool, **not** a veterinary product: it names no medicine or dose and ships no vaccination schedule. Withdrawal days and next-vaccine dates are read from your own rows (as your vet or hatchery gave them) and only compared against your recorded sale date.

## Key Features

- **Broiler economics:** FCR, cost per kg, break-even sale price per kg, profit at your recorded sale price, feed cost share.
- **Layer economics:** hen-day %, saleable eggs after breakage, cost per egg, profit at your egg price.
- **Mortality watch:** mortality + cull %, single-day spike detection, operator-set warn/limit thresholds.
- **Birds balance:** placed − dead − culled − sold must equal your closing count, or the batch is `CRITICAL`.
- **Record quality:** missing daily rows, duplicate dates, rows before placement, broken eggs exceeding collected, sale count without sale weight.
- **Safety date checks:** sale before a farmer-recorded medicine withdrawal period ends (`CRITICAL`), active withdrawal, farmer-recorded vaccine due date passed, feed stock running low at the recent daily rate.
- **Reports:** text (English or Bangla labels), JSON, and CSV; `--strict` exits `2` on any `CRITICAL` batch for automation.

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Architecture: batches.csv and daily.csv flow into the audit engine, which emits text, JSON, or CSV reports" width="100%"></p>

`batches.csv` (placement, costs, sale) and `daily.csv` (feed, deaths, eggs, farmer-recorded medicine/vaccine dates) are loaded by `poultry_batch_guard/core.py`, audited per batch, and rendered by `report.py` through the CLI in `cli.py`. No network calls, no database, standard library only.

## Quick Start

Requires Python 3.10+. Clone the repository, then run the bundled fictional example:

```bash
git clone https://github.com/abusamet/poultry-batch-guard.git
cd poultry-batch-guard
python3 -m poultry_batch_guard audit \
  --batches examples/batches.csv \
  --daily examples/daily.csv \
  --as-of 2026-12-28
```

Verified output:

```text
Poultry batch audit
B-101 (broiler) verdict=WATCH mortality=4.0% feed kg=1400.12 FCR=1.716 cost/kg Tk=170.11 cost/egg Tk=None hen-day%=None total cost Tk=138808.64 profit Tk=3991.36 flags=MORTALITY_SPIKE_DAY
L-201 (layer) verdict=OK mortality=0.33% feed kg=238.0 FCR=None cost/kg Tk=None cost/egg Tk=12.54 hen-day%=81.78 total cost Tk=21160.0 profit Tk=771.0 flags=none
```

Other formats and options:

```bash
python3 -m poultry_batch_guard audit --batches examples/batches.csv --daily examples/daily.csv --format json
python3 -m poultry_batch_guard audit --batches examples/batches.csv --daily examples/daily.csv --lang bn --strict
python3 -m pytest -q   # 13 tests
```

### Input columns

`batches.csv`: `batch_id, bird_type, placed_date, placed_count, chick_cost_total, other_cost_total, feed_stock_kg, closing_count, sale_date, sale_count, sale_weight_kg, sale_price_per_kg, egg_price_each`. For layers audited over a period, record the share of chick/other costs you want charged to that period. Leave unknown cells empty.

`daily.csv`: `batch_id, date, feed_kg, feed_cost, dead, culled, eggs_collected, eggs_broken, avg_weight_kg, medicine_name, medicine_last_dose_date, withdrawal_days, next_vaccine_due`. The last four columns are your own vet/hatchery records; the tool only compares dates.

## Agentic Prompts & Automation

- [`prompts/system_agent.md`](prompts/system_agent.md) — a guardrailed system prompt for an AI assistant that explains audit output to a farmer without ever giving veterinary advice or inventing numbers.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — a weekly check workflow using `--format json --strict` so a `CRITICAL` batch blocks a sale until a human reads the flags.

## Honest Limitations

- Thresholds (mortality warn/limit, spike size, feed-stock days) are operator settings with plain defaults — they are not veterinary or industry standards, and passing them does not mean a flock is healthy.
- FCR here is total recorded feed ÷ total recorded sale weight; it is only as honest as the notebook. Missing rows are flagged, not guessed.
- Cost per egg charges whatever chick/other costs you recorded for the period; how you amortise pullet cost is your accounting choice.
- This tool never diagnoses disease. Sick birds mean: call a registered veterinarian.

## Roadmap

- Sack-to-kg feed entry helper (50 kg sacks, part-sack estimates).
- Week-over-week batch comparison report.
- Bangla-digit CSV input normalisation.

## Contributing

Issues and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). Keep it offline and dependency-free, and never add veterinary advice or a built-in vaccination schedule.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Abu Samet Ibna Haque.

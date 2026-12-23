# NBP FX & Gold Pipeline

[![Update NBP data](https://github.com/jankuras-dataanalyst/nbp-fx-pipeline/actions/workflows/update-data.yml/badge.svg)](https://github.com/jankuras-dataanalyst/nbp-fx-pipeline/actions/workflows/update-data.yml)
[![Tests](https://github.com/jankuras-dataanalyst/nbp-fx-pipeline/actions/workflows/tests.yml/badge.svg)](https://github.com/jankuras-dataanalyst/nbp-fx-pipeline/actions/workflows/tests.yml)

An automated ETL pipeline that collects the official exchange rates and gold prices of the
**National Bank of Poland (NBP)** every business day, validates them, stores the full
history since 2002, and publishes analysis-ready tables for Power BI and a live web dashboard.

No server, no database to host and no cost: the pipeline runs on **GitHub Actions**, and the data is versioned in this repository.

| | |
|---|---|
| **Source** | [NBP Web API](https://api.nbp.pl/en.html), table A (average rates) and gold prices |
| **History** | FX since 2002-01-02 (200k+ rates, 53 currencies), gold since 2013-01-02 |
| **Schedule** | Mon–Fri, 12:30 UTC (after NBP publishes the daily table) |
| **Stack** | Python · pandas · DuckDB (SQL) · pytest · GitHub Actions · Power BI |

---

## Analysis: 25 years of the Polish zloty

The notebook [`notebooks/fx_analysis.ipynb`](notebooks/fx_analysis.ipynb) (pandas + matplotlib) uses the collected
history to look at how the zloty behaved against the major currencies, how hard each crisis hit it, and how much of the
rise in the gold price in PLN is really a weaker zloty.

Key findings (data to 18 Dec 2026):

- **The Swiss franc doubled** against the zloty since 2002 (+100%); the euro rose ~25%, and the pound is cheaper than in 2002.
- **The 2008–09 crisis was the worst episode by far:** the dollar became 84% and the franc 59% more expensive within seven months.
- **The largest one-day move in 25 years** is CHF +16.5% on 15 Jan 2015 (Swiss central bank removed the EUR/CHF floor).
- **All major currencies move together against PLN** (correlation 0.62–0.82), so spreading savings across EUR/USD/CHF reduces currency risk only partly.
- **Gold rose ×2.2 in USD but ×3.0 in PLN** since 2013: the difference is the dollar becoming ~35% more expensive against the zloty.

![Crisis impact](notebooks/figures/03_crisis_impact.png)
![Gold in PLN vs USD](notebooks/figures/07_gold_pln_vs_usd.png)

## Power BI report

**[Open the report online](https://app.powerbi.com/view?r=eyJrIjoiMzEyZTFkMjktOGIwOS00NDFmLWE3OTEtODBiOGEyNzc0MzllIiwidCI6IjA1YzZhY2MwLWY5MzktNDg0OC1hMzA5LTgyZjkyOWQ0MzQyMSJ9)**.
The project is stored in [`powerbi/`](powerbi) as a Power BI Project (PBIP: TMDL model + PBIR report), so every
query, relationship and DAX measure is readable and versioned in Git.

- **Source:** the CSV exports in this repository, read directly from GitHub (Power Query `Web.Contents`), so the report follows the pipeline.
- **Model:** star schema with `Currency` and `Date` dimensions; `FX Daily`, `Gold Daily` and `FX Yearly` facts.
- **DAX:** latest rate, 1-day / 1-month / 1-year change, change in the selected period, high/low, annualised volatility, gold "zloty effect".
- **Pages:** Overview (major currencies, all quoted currencies), Currency Explorer (any currency and period), Gold (PLN vs USD).

## Architecture

```mermaid
flowchart LR
    A[NBP Web API] -->|"Extract<br/>requests, 93-day chunks,<br/>retries"| B[Transform<br/>pandas]
    B --> C{Validate<br/>data-quality checks}
    C -->|fail| X[Run fails<br/>GitHub e-mail alert]
    C -->|pass| D[(Load<br/>CSV per year<br/>versioned in Git)]
    D --> E[DuckDB<br/>SQL models]
    E --> F[CSV star schema<br/>Power BI]
    E --> G[JSON<br/>website charts]
    S[GitHub Actions<br/>cron Mon-Fri] -.-> A
```

1. **Extract:** downloads only the days missing since the last run (the first run backfills the whole history). The API accepts at most 93 days per request, so longer periods are split into chunks. HTTP 404 means "no publication" (weekends, holidays), not an error.
2. **Transform:** flattens the nested JSON into a tidy fact table (`date, code, mid, table_no`) and checks the response schema.
3. **Validate:** no nulls, no duplicates, positive rates, no future dates, plausible currency count, all major currencies present, and no implausible one-day jumps (also across the boundary between stored and new data).
4. **Load:** idempotent upsert into yearly CSV files. A daily run touches only the current year's file, so every update is a small, reviewable Git commit.
5. **Export:** an in-memory DuckDB database runs the SQL models in [`sql/`](sql) and writes CSV tables for Power BI and compact JSON for the website.
6. **Monitor:** a freshness check fails the run if no new table has arrived for 7 days, and every run writes a report to the GitHub Actions job summary.

## Data-quality findings

Profiling the full history uncovered issues that a naive script would have silently mis-loaded:

- **Two API formats.** Tables up to 2004-04-30 use a legacy structure (`country` + `symbol` instead of `currency`). The schema check caught it on the first backfill; the transform now supports both formats explicitly and still fails on any *unknown* structure.
- **The euro listed several times in one table.** Legacy tables quote EUR once per euro-area country (e.g. "RFN", "Francja", "UGW"). The repeats are collapsed only if the rates are identical; conflicting repeats stop the run.
- **The currency basket changes over time.** It ranged from 14 currencies (2002) to 37 (2011–2013), dropping pre-euro currencies (ATS, FRF, ITL…), currencies of countries that later adopted the euro (SKK, LTL, HRK, BGN…) and RUB after 2022-03-08. Validation thresholds are based on this profile, not on guesses.
- **Real extreme moves are allowed, errors are not.** The largest one-day move of a major currency is CHF +16.5% on 2015-01-15 (the SNB removed the EUR/CHF floor). The jump threshold (25%) accepts it but would reject a typo-sized error.

## Outputs

| File | Description |
|---|---|
| `data/fx_rates/fx_rates_YYYY.csv` | Fact table: every table-A mid rate (source of truth) |
| `data/gold/gold_prices.csv` | Gold price, PLN per 1 g |
| `data/reference/currencies.csv` | Currency dimension with English names (new codes are added automatically) |
| `data/exports/dim_currency.csv` | Currency dimension + coverage, `is_active`, `is_major` |
| `data/exports/fact_fx_daily.csv` | Daily rates for Power BI |
| `data/exports/fact_gold_daily.csv` | Gold in PLN, EUR and USD (per gram and per troy ounce) |
| `data/exports/fx_monthly_summary.csv` | Monthly open/close/low/high/avg, MoM change, realised volatility |
| `data/exports/fx_yearly_change.csv` | Calendar-year change of each currency vs PLN |
| `data/exports/latest_rates.csv` | Newest rates with 1-day, 1-month and 1-year change |
| `data/exports/site/*.json` | Compact series for the web dashboard + `metadata.json` (last run) |

## SQL models

The analytics layer is plain SQL executed by DuckDB, see [`sql/`](sql):

| Model | Techniques |
|---|---|
| `01_dim_currency.sql` | aggregation, scalar subqueries |
| `02_latest_rates.sql` | `LAG` window function, **`ASOF JOIN`** to find the rate "one month / one year ago" without a calendar table |
| `03_monthly_summary.sql` | log returns, `arg_min`/`arg_max` for open/close, annualised volatility |
| `04_rolling_volatility.sql` | named `WINDOW` with a 30-row frame, `QUALIFY` |
| `05_gold_prices.sql` | `ASOF JOIN` between gold and FX; separates the gold effect from the zloty effect |
| `06_yearly_change.sql` | year-end close vs previous year-end close |

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -e ".[dev]"

nbp-pipeline                                 # incremental update
nbp-pipeline --full-refresh                  # rebuild everything from 2002
nbp-pipeline --database data/nbp.duckdb      # also save a DuckDB file for ad-hoc SQL
pytest                                       # 31 offline tests

pip install -e ".[analysis]"                 # notebook dependencies
jupyter lab notebooks/fx_analysis.ipynb
```

## Project structure

```
├── .github/workflows/   update-data.yml (daily schedule), tests.yml (CI)
├── data/                stored data and exports (updated by the pipeline)
├── notebooks/           analysis notebook + exported figures
├── powerbi/             Power BI project (PBIP)
├── sql/                 SQL analytics models (DuckDB)
├── src/nbp_pipeline/    extract · transform · validate · load · reference · export · pipeline
├── tests/               pytest suite (no network needed)
└── requirements.txt     exact versions of the libraries used by the automatic runs
```

---

Author: **Jan Kuraś**, Data Analyst

## License

Code (Python, SQL, notebooks and the Power BI project): [MIT License](LICENSE), © 2026 Jan Kuraś.

Data in `data/` is not covered by the MIT License. Source: Narodowy Bank Polski (National Bank of Poland), public [NBP Web API](https://api.nbp.pl/en.html),
table A and gold prices. The time of the last download is in [`data/exports/site/metadata.json`](data/exports/site/metadata.json). The rates are stored as published;
the tables in `data/exports/` (changes, averages, volatility, gold in EUR and USD) are my own calculations.

This is portfolio work, not financial or investment advice. It is not connected with or endorsed by NBP.

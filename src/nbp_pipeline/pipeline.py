"""Orchestrates one pipeline run: extract -> transform -> validate -> load -> export.

Usage:
    nbp-pipeline                 # incremental update (first run backfills full history)
    nbp-pipeline --full-refresh  # re-download everything from 2002
    nbp-pipeline --database data/nbp.duckdb   # also save a DuckDB file for ad-hoc SQL
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import __version__, config, export, extract, load, reference, transform, validate
from .errors import PipelineError

log = logging.getLogger("nbp_pipeline")


def _next_start(last: date | None, first_available: date) -> date:
    return first_available if last is None else last + timedelta(days=1)


def _last_date(df) -> date | None:
    return None if df.empty else df["date"].max().date()


def run(full_refresh: bool = False, today: date | None = None, database: Path | None = None) -> dict:
    started = time.perf_counter()
    today = today or datetime.now(timezone.utc).date()
    session = extract.make_session()

    if full_refresh:
        log.info("Full refresh: removing stored FX and gold data")
        shutil.rmtree(config.FX_DIR, ignore_errors=True)
        config.GOLD_FILE.unlink(missing_ok=True)

    # --- FX rates (table A) ---------------------------------------------------
    stored_fx = load.read_fx()
    fx_start = _next_start(_last_date(stored_fx), config.FX_START_DATE)
    new_fx = transform.empty_fx()
    added_codes: list[str] = []
    if fx_start <= today:
        raw_fx = extract.fetch_fx_tables(fx_start, today, session)
        new_fx = transform.fx_tables_to_frame(raw_fx)
        validate.validate_fx(new_fx, stored_fx, today)
        added_codes = reference.register_new_codes(set(new_fx["code"]), transform.currency_names(raw_fx))
        load.upsert_fx(new_fx)

    # --- Gold -----------------------------------------------------------------
    stored_gold = load.read_gold()
    gold_start = _next_start(_last_date(stored_gold), config.GOLD_START_DATE)
    new_gold = transform.empty_gold()
    if gold_start <= today:
        new_gold = transform.gold_to_frame(extract.fetch_gold_prices(gold_start, today, session))
        validate.validate_gold(new_gold, stored_gold, today)
        load.upsert_gold(new_gold)

    # --- Analytics exports ----------------------------------------------------
    fx, gold = load.read_fx(), load.read_gold()
    con = export.connect(fx, gold, reference.read_currencies())
    results = export.build_exports(con)
    if database:
        export.save_database(con, database)

    summary = {
        "pipeline_version": __version__,
        "run_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": "success",
        "fx_last_date": str(_last_date(fx)),
        "gold_last_date": str(_last_date(gold)),
        "fx_new_rows": len(new_fx),
        "fx_new_tables": int(new_fx["date"].nunique()),
        "gold_new_rows": len(new_gold),
        "fx_total_rows": len(fx),
        "fx_total_tables": int(fx["date"].nunique()),
        "gold_total_rows": len(gold),
        "currencies_total": int(fx["code"].nunique()),
        "currencies_active": int(results["01_dim_currency.sql"]["is_active"].sum()),
        "new_currency_codes": added_codes,
        "duration_seconds": round(time.perf_counter() - started, 2),
        "source": "National Bank of Poland Web API (https://api.nbp.pl)",
    }
    export.write_metadata(summary)

    # A source that stops publishing must not go unnoticed (checked after exports,
    # so the run still fails while the stored data stays consistent).
    validate.check_freshness(_last_date(fx), today, "FX table A")
    validate.check_freshness(_last_date(gold), today, "Gold prices")
    return summary


def _write_github_summary(summary: dict | None, error: Exception | None) -> None:
    """Render a Markdown run report in the GitHub Actions job summary."""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    lines = ["## NBP pipeline run", ""]
    if error:
        lines += [f"**Status:** ❌ failed: `{type(error).__name__}`", "", "```", str(error)[:3000], "```"]
    if summary:
        lines += ["| Metric | Value |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in summary.items()]
    with open(path, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NBP exchange rates & gold ETL pipeline")
    parser.add_argument("--full-refresh", action="store_true", help="re-download the full history")
    parser.add_argument("--database", type=Path, help="also save a DuckDB database file to this path")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    args = parser.parse_args(argv)

    logging.basicConfig(level=args.log_level, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    summary, error = None, None
    try:
        summary = run(full_refresh=args.full_refresh, database=args.database)
        log.info("Run finished: %s", summary)
        return 0
    except PipelineError as exc:          # data problem detected by our checks
        error = exc
        log.error("Pipeline failed: %s", exc)
        return 1
    except Exception as exc:              # network / unexpected error: keep the traceback
        error = exc
        log.exception("Pipeline crashed")
        return 1
    finally:
        _write_github_summary(summary, error)


if __name__ == "__main__":
    sys.exit(main())

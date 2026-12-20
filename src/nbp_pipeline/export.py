"""Analytics layer: load the stored data into an in-memory DuckDB database, run
the SQL models from sql/ and write the results.

Outputs
- data/exports/*.csv        model tables for Power BI (star schema: dim + facts)
- data/exports/site/*.json  compact series for the portfolio website charts
"""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path

import duckdb
import pandas as pd

from . import config

log = logging.getLogger(__name__)

# SQL model -> CSV export name
CSV_MODELS = {
    "01_dim_currency.sql": "dim_currency.csv",
    "02_latest_rates.sql": "latest_rates.csv",
    "03_monthly_summary.sql": "fx_monthly_summary.csv",
    "05_gold_prices.sql": "fact_gold_daily.csv",
    "06_yearly_change.sql": "fx_yearly_change.csv",
}


def connect(fx: pd.DataFrame, gold: pd.DataFrame, currencies: pd.DataFrame) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB with the tables the SQL models expect."""
    con = duckdb.connect()
    con.register("fx_df", fx)
    con.register("gold_df", gold)
    con.register("currencies_df", currencies)
    con.execute("""
        CREATE TABLE fx_rates AS
        SELECT CAST(date AS DATE) AS date, CAST(code AS VARCHAR) AS code, mid, CAST(table_no AS VARCHAR) AS table_no
        FROM fx_df
    """)
    con.execute("CREATE TABLE gold AS SELECT CAST(date AS DATE) AS date, price_pln_per_g FROM gold_df")
    con.execute("CREATE TABLE currencies AS SELECT CAST(code AS VARCHAR) AS code, name_en, name_pl FROM currencies_df")
    con.execute("CREATE TABLE major_currencies AS SELECT unnest(?::VARCHAR[]) AS code", [list(config.MAJOR_CURRENCIES)])
    for name in ("fx_df", "gold_df", "currencies_df"):
        con.unregister(name)
    return con


def run_model(con: duckdb.DuckDBPyConnection, sql_file: str) -> pd.DataFrame:
    return con.execute((config.SQL_DIR / sql_file).read_text(encoding="utf-8")).df()


def _write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df = df.copy()
    numeric = df.select_dtypes("float").columns
    df[numeric] = df[numeric].round(6)
    df.to_csv(path, index=False, date_format="%Y-%m-%d", lineterminator="\n")


def _clean(value):
    """JSON-safe scalar: NaN -> null, numpy/pandas types -> Python types."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float):
        return None if math.isnan(value) else round(value, 6)
    return value


def _write_json(obj, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def _wide_series(long: pd.DataFrame, value: str, codes: tuple[str, ...]) -> dict:
    """Long (date, code, value) -> {"dates": [...], "series": {code: [...]}}."""
    wide = long.pivot(index="date", columns="code", values=value).sort_index()
    return {
        "dates": [d.strftime("%Y-%m-%d") for d in wide.index],
        "series": {c: [_clean(v) for v in wide[c]] for c in codes if c in wide},
    }


def build_exports(con: duckdb.DuckDBPyConnection, export_dir: Path = config.EXPORT_DIR) -> dict[str, pd.DataFrame]:
    results = {sql: run_model(con, sql) for sql in CSV_MODELS}
    for sql, csv_name in CSV_MODELS.items():
        _write_csv(results[sql], export_dir / csv_name)

    fact_fx = con.execute("SELECT date, code, mid FROM fx_rates ORDER BY date, code").df()
    _write_csv(fact_fx, export_dir / "fact_fx_daily.csv")

    site = export_dir / "site"
    majors = config.MAJOR_CURRENCIES

    latest = results["02_latest_rates.sql"]
    _write_json({
        "as_of": _clean(latest["date"].max()),
        "rates": [{k: _clean(v) for k, v in row.items() if k != "date"} for row in latest.to_dict("records")],
    }, site / "latest_rates.json")

    _write_json(_wide_series(fact_fx[fact_fx["code"].isin(majors)], "mid", majors), site / "fx_major_daily.json")
    _write_json(_wide_series(run_model(con, "04_rolling_volatility.sql"), "volatility_30d", majors),
                site / "fx_major_volatility_30d.json")

    gold = results["05_gold_prices.sql"]
    _write_json({
        "dates": [d.strftime("%Y-%m-%d") for d in gold["date"]],
        "series": {col: [_clean(v) for v in gold[col]] for col in ("price_pln_per_g", "price_usd_per_g")},
    }, site / "gold_daily.json")

    yearly = results["06_yearly_change.sql"]
    yearly = yearly[yearly["code"].isin(majors) & yearly["change_yoy"].notna()]
    _write_json(
        [{k: _clean(v) for k, v in row.items()} for row in yearly.to_dict("records")],
        site / "fx_major_yearly_change.json",
    )
    log.info("Exports written to %s", export_dir)
    return results


def write_metadata(info: dict, export_dir: Path = config.EXPORT_DIR) -> None:
    _write_json(info, export_dir / "site" / "metadata.json")


def save_database(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    """Persist the in-memory tables to a DuckDB file for ad-hoc SQL exploration."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con.execute("ATTACH ? AS target", [str(path)])
    con.execute("COPY FROM DATABASE memory TO target")
    con.execute("DETACH target")
    log.info("DuckDB database saved to %s", path)

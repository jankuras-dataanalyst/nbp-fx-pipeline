"""Load: persist tidy data as CSV files tracked in Git.

FX rates are partitioned by year (data/fx_rates/fx_rates_YYYY.csv), so a daily
update only touches the current year's file and the Git diff stays small.
Writes are idempotent: re-loading the same rows never creates duplicates.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from . import config
from .transform import FX_COLUMNS, GOLD_COLUMNS, empty_fx, empty_gold

log = logging.getLogger(__name__)

_CSV_OPTIONS = {"index": False, "date_format": "%Y-%m-%d", "lineterminator": "\n"}


def _read_csv(path: Path, columns: list[str]) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"], dtype={"code": "string", "table_no": "string"})
    return df[columns]


def read_fx(fx_dir: Path = config.FX_DIR) -> pd.DataFrame:
    files = sorted(fx_dir.glob("fx_rates_*.csv"))
    if not files:
        return empty_fx()
    df = pd.concat([_read_csv(f, FX_COLUMNS) for f in files], ignore_index=True)
    return df.sort_values(["date", "code"], ignore_index=True)


def read_gold(gold_file: Path = config.GOLD_FILE) -> pd.DataFrame:
    if not gold_file.exists():
        return empty_gold()
    return _read_csv(gold_file, GOLD_COLUMNS).sort_values("date", ignore_index=True)


def upsert_fx(new: pd.DataFrame, fx_dir: Path = config.FX_DIR) -> None:
    if new.empty:
        return
    fx_dir.mkdir(parents=True, exist_ok=True)
    for year, part in new.groupby(new["date"].dt.year):
        path = fx_dir / f"fx_rates_{year}.csv"
        if path.exists():
            part = pd.concat([_read_csv(path, FX_COLUMNS), part], ignore_index=True)
        part = (
            part.drop_duplicates(["date", "code"], keep="last")
            .sort_values(["date", "code"], ignore_index=True)
        )
        part.to_csv(path, **_CSV_OPTIONS)
        log.info("Wrote %s (%d rows)", path.name, len(part))


def upsert_gold(new: pd.DataFrame, gold_file: Path = config.GOLD_FILE) -> None:
    if new.empty:
        return
    gold_file.parent.mkdir(parents=True, exist_ok=True)
    combined = pd.concat([read_gold(gold_file), new], ignore_index=True) if gold_file.exists() else new
    combined = combined.drop_duplicates("date", keep="last").sort_values("date", ignore_index=True)
    combined.to_csv(gold_file, **_CSV_OPTIONS)
    log.info("Wrote %s (%d rows)", gold_file.name, len(combined))

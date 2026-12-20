"""Data-quality checks. A failed check stops the run before anything is written."""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd

from . import config
from .errors import DataValidationError, StaleDataError

log = logging.getLogger(__name__)


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise DataValidationError(message)


def _check_jumps(existing: pd.DataFrame, new: pd.DataFrame, key: str | None, value: str, limit: float) -> None:
    """Fail on day-over-day moves larger than `limit`, including the jump between
    the last stored observation and the first new one."""
    if key is None:
        tail = existing.tail(1)
        series = pd.concat([tail, new]).sort_values("date")
        change = series[value].pct_change().abs()
    else:
        tail = existing.sort_values("date").groupby(key).tail(1)
        series = pd.concat([tail, new]).sort_values([key, "date"])
        change = series.groupby(key)[value].pct_change().abs()
    suspicious = series[change > limit]
    _require(
        suspicious.empty,
        f"implausible one-day move (> {limit:.0%}) in {value}:\n{suspicious.to_string(index=False)}",
    )


def validate_fx(new: pd.DataFrame, existing: pd.DataFrame, today: date | None = None) -> None:
    if new.empty:
        return
    today = today or date.today()

    _require(not new.isna().any().any(), "FX data contains missing values")
    _require(bool((new["mid"] > 0).all()), "FX data contains non-positive rates")
    dup = new[new.duplicated(["date", "code"], keep=False)]
    _require(dup.empty, f"duplicate (date, code) rows:\n{dup.to_string(index=False)}")
    _require(new["date"].max().date() <= today, f"FX data contains a future date: {new['date'].max().date()}")
    if not existing.empty:
        _require(
            new["date"].min() > existing["date"].max(),
            "new FX data overlaps data already stored",
        )

    per_day = new.groupby("date")["code"].nunique()
    odd = per_day[(per_day < config.MIN_CURRENCIES_PER_TABLE) | (per_day > config.MAX_CURRENCIES_PER_TABLE)]
    _require(odd.empty, f"unexpected number of currencies per table:\n{odd.to_string()}")

    majors = new[new["code"].isin(config.MAJOR_CURRENCIES)]
    majors_per_day = majors.groupby("date")["code"].nunique()
    incomplete = majors_per_day[majors_per_day < len(config.MAJOR_CURRENCIES)]
    _require(
        incomplete.empty and len(majors_per_day) == new["date"].nunique(),
        f"major currencies {config.MAJOR_CURRENCIES} missing on some days",
    )

    existing_majors = existing[existing["code"].isin(config.MAJOR_CURRENCIES)]
    _check_jumps(existing_majors, majors, "code", "mid", config.MAX_DAILY_MOVE_FX)
    log.info("FX validation passed: %d rows, %d tables", len(new), new["date"].nunique())


def validate_gold(new: pd.DataFrame, existing: pd.DataFrame, today: date | None = None) -> None:
    if new.empty:
        return
    today = today or date.today()

    _require(not new.isna().any().any(), "gold data contains missing values")
    _require(bool((new["price_pln_per_g"] > 0).all()), "gold data contains non-positive prices")
    _require(not new["date"].duplicated().any(), "gold data contains duplicate dates")
    _require(new["date"].max().date() <= today, "gold data contains a future date")
    if not existing.empty:
        _require(new["date"].min() > existing["date"].max(), "new gold data overlaps data already stored")

    _check_jumps(existing, new, None, "price_pln_per_g", config.MAX_DAILY_MOVE_GOLD)
    log.info("Gold validation passed: %d rows", len(new))


def check_freshness(last_date: date | None, today: date, name: str) -> None:
    """Detect a silently broken source: NBP answers 404 both for 'no data yet' and for
    a wrong URL, so a long period without new data must be treated as a failure."""
    if last_date is None:
        raise StaleDataError(f"{name}: no data stored at all")
    age = (today - last_date).days
    if age > config.MAX_DATA_AGE_DAYS:
        raise StaleDataError(
            f"{name}: newest observation is from {last_date} ({age} days old, "
            f"limit {config.MAX_DATA_AGE_DAYS}). Check the NBP API."
        )

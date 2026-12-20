"""Transform: validate the raw JSON structure and flatten it into tidy tables.

FX fact table (long format, one row per currency per publication day):
    date | code | mid | table_no
Gold:
    date | price_pln_per_g

Currency names are not stored in the fact table; they live in the currency
dimension (data/reference/currencies.csv, see reference.py).

Two historical response formats exist in table A:
- current  : {"currency": "dolar amerykański", "code": "USD", "mid": 4.1458}
- legacy   : {"country": "USA", "symbol": "787", "code": "USD", "mid": 3.948}
  (tables from 2002 to ~2004). Legacy tables also list the euro several times,
  once per euro-area country (e.g. "RFN", "Francja", "UGW"), always with the
  same rate. These repeats are collapsed; conflicting repeats raise an error.
"""

from __future__ import annotations

import pandas as pd

from .errors import DataValidationError, SchemaChangedError

FX_COLUMNS = ["date", "code", "mid", "table_no"]
GOLD_COLUMNS = ["date", "price_pln_per_g"]

_FX_TABLE_KEYS = {"table", "no", "effectiveDate", "rates"}
_FX_RATE_KEYS = {"code", "mid"}
_FX_NAME_KEYS = ("currency", "country")  # current format, legacy format
_GOLD_KEYS = {"data", "cena"}


def _check_keys(record: dict, expected: set[str], where: str) -> None:
    missing = expected - record.keys()
    if missing:
        raise SchemaChangedError(
            f"NBP API response changed: {where} is missing keys {sorted(missing)}; "
            f"got {sorted(record.keys())}"
        )


def empty_fx() -> pd.DataFrame:
    return pd.DataFrame({
        "date": pd.Series(dtype="datetime64[ns]"),
        "code": pd.Series(dtype="string"),
        "mid": pd.Series(dtype="float64"),
        "table_no": pd.Series(dtype="string"),
    })


def empty_gold() -> pd.DataFrame:
    return pd.DataFrame({
        "date": pd.Series(dtype="datetime64[ns]"),
        "price_pln_per_g": pd.Series(dtype="float64"),
    })


def fx_tables_to_frame(tables: list[dict]) -> pd.DataFrame:
    """Flatten nested table A publications into one row per currency per day."""
    rows = []
    for table in tables:
        _check_keys(table, _FX_TABLE_KEYS, "exchange-rate table")
        for rate in table["rates"]:
            where = f"rate in table {table['no']}"
            _check_keys(rate, _FX_RATE_KEYS, where)
            if not any(key in rate for key in _FX_NAME_KEYS):
                raise SchemaChangedError(f"NBP API response changed: {where} has neither 'currency' nor 'country'")
            rows.append({
                "date": table["effectiveDate"],
                "code": rate["code"],
                "mid": rate["mid"],
                "table_no": table["no"],
            })
    if not rows:
        return empty_fx()

    df = pd.DataFrame(rows, columns=FX_COLUMNS)
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    df["code"] = df["code"].str.strip().str.upper().astype("string")
    df["table_no"] = df["table_no"].astype("string")
    df["mid"] = pd.to_numeric(df["mid"], errors="raise").astype("float64")

    # Legacy tables repeat the euro once per euro-area country: keep one row,
    # but only if every repeat carries the same rate.
    conflicts = df.groupby(["date", "code"])["mid"].nunique()
    conflicts = conflicts[conflicts > 1]
    if not conflicts.empty:
        raise DataValidationError(f"one currency has different rates in the same table:\n{conflicts.to_string()}")
    df = df.drop_duplicates(["date", "code"])

    return df.sort_values(["date", "code"], ignore_index=True)


def currency_names(tables: list[dict]) -> dict[str, str]:
    """Latest Polish currency name per code, from current-format records only."""
    names: dict[str, str] = {}
    for table in sorted(tables, key=lambda t: t["effectiveDate"]):
        for rate in table["rates"]:
            if "currency" in rate:
                names[rate["code"].strip().upper()] = rate["currency"].strip()
    return names


def gold_to_frame(prices: list[dict]) -> pd.DataFrame:
    """Convert the gold price list into a two-column table."""
    for price in prices:
        _check_keys(price, _GOLD_KEYS, "gold price")
    if not prices:
        return empty_gold()

    df = pd.DataFrame(prices).rename(columns={"data": "date", "cena": "price_pln_per_g"})[GOLD_COLUMNS]
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    df["price_pln_per_g"] = pd.to_numeric(df["price_pln_per_g"], errors="raise").astype("float64")
    return df.sort_values("date", ignore_index=True)

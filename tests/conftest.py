"""Shared fixtures: small synthetic NBP payloads in both historical formats."""

import pandas as pd
import pytest

from nbp_pipeline import transform

MAJORS = {"EUR": 4.30, "USD": 4.00, "CHF": 4.50, "GBP": 5.00}
FILLERS = ["AUD", "CAD", "CZK", "DKK", "HUF", "JPY", "NOK", "SEK", "XDR", "ZAR"]


def make_table(day: str, no: str, shift: float = 0.0, legacy: bool = False) -> dict:
    """One table A publication with 14 currencies (the historical minimum)."""
    rates = []
    for code, mid in {**MAJORS, **{c: 1.0 for c in FILLERS}}.items():
        record = {"code": code, "mid": round(mid + shift, 4)}
        if legacy:
            record.update({"country": f"country-{code}", "symbol": "000"})
        else:
            record["currency"] = f"name-{code}"
        rates.append(record)
    if legacy:  # legacy tables repeat the euro once per euro-area country
        rates.append({"country": "UGW", "symbol": "978", "code": "EUR", "mid": round(MAJORS["EUR"] + shift, 4)})
    return {"table": "A", "no": no, "effectiveDate": day, "rates": rates}


@pytest.fixture
def raw_tables():
    return [
        make_table("2024-01-02", "001/A/NBP/2024"),
        make_table("2024-01-03", "002/A/NBP/2024", shift=0.01),
        make_table("2024-01-04", "003/A/NBP/2024", shift=0.02),
    ]


@pytest.fixture
def fx_frame(raw_tables):
    return transform.fx_tables_to_frame(raw_tables)


@pytest.fixture
def gold_frame():
    return transform.gold_to_frame([
        {"data": "2024-01-02", "cena": 250.10},
        {"data": "2024-01-03", "cena": 251.40},
        {"data": "2024-01-04", "cena": 249.90},
    ])


@pytest.fixture
def currencies():
    codes = list(MAJORS) + FILLERS
    return pd.DataFrame({"code": codes, "name_en": codes, "name_pl": codes}, dtype="string")

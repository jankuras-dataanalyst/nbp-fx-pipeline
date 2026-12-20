"""Currency dimension: data/reference/currencies.csv (code, name_en, name_pl).

The file is curated by hand (English names). If NBP starts quoting a currency
that is not in the file yet, it is appended automatically with its Polish name
from the API and reported as a warning, so the run never breaks on a benign
change, but the new code is visible in the run summary.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from . import config

log = logging.getLogger(__name__)

CURRENCY_FILE = config.REFERENCE_DIR / "currencies.csv"
COLUMNS = ["code", "name_en", "name_pl"]


def read_currencies(path: Path = CURRENCY_FILE) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame({c: pd.Series(dtype="string") for c in COLUMNS})
    return pd.read_csv(path, dtype="string", keep_default_na=False)[COLUMNS]


def register_new_codes(codes: set[str], names_pl: dict[str, str], path: Path = CURRENCY_FILE) -> list[str]:
    """Append codes missing from the dimension. Returns the list of added codes."""
    current = read_currencies(path)
    missing = sorted(codes - set(current["code"]))
    if not missing:
        return []
    added = pd.DataFrame({
        "code": missing,
        "name_en": [names_pl.get(c, c) for c in missing],   # placeholder until curated
        "name_pl": [names_pl.get(c, "") for c in missing],
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    (
        pd.concat([current, added], ignore_index=True)
        .sort_values("code", ignore_index=True)
        .to_csv(path, index=False, lineterminator="\n")
    )
    log.warning("New currency codes added to %s: %s (add English names)", path.name, ", ".join(missing))
    return missing

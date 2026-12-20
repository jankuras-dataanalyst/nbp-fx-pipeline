"""Extract: download exchange-rate tables and gold prices from the NBP Web API.

API documentation: https://api.nbp.pl/en.html
- One request may cover at most 93 days, so longer periods are split into chunks.
- HTTP 404 means "no publication in this range" (weekends, holidays), not an error.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from datetime import date, timedelta

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from . import config

log = logging.getLogger(__name__)


def make_session() -> requests.Session:
    """HTTP session with retries and exponential backoff for transient errors."""
    retry = Retry(
        total=5,
        backoff_factor=1.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update({"User-Agent": config.USER_AGENT, "Accept": "application/json"})
    return session


def date_chunks(start: date, end: date, max_days: int = config.MAX_RANGE_DAYS) -> Iterator[tuple[date, date]]:
    """Split [start, end] into consecutive, non-overlapping ranges of at most max_days days."""
    current = start
    while current <= end:
        chunk_end = min(current + timedelta(days=max_days - 1), end)
        yield current, chunk_end
        current = chunk_end + timedelta(days=1)


def _get_json(session: requests.Session, url: str) -> list[dict]:
    response = session.get(url, timeout=config.REQUEST_TIMEOUT)
    if response.status_code == 404:
        return []
    response.raise_for_status()
    return response.json()


def _fetch_range(session: requests.Session | None, path: str, start: date, end: date, label: str) -> list[dict]:
    session = session or make_session()
    records: list[dict] = []
    for chunk_start, chunk_end in date_chunks(start, end):
        url = f"{config.API_BASE}/{path}/{chunk_start:%Y-%m-%d}/{chunk_end:%Y-%m-%d}/?format=json"
        payload = _get_json(session, url)
        log.debug("%s %s..%s: %d records", label, chunk_start, chunk_end, len(payload))
        records.extend(payload)
    log.info("%s: fetched %d records for %s..%s", label, len(records), start, end)
    return records


def fetch_fx_tables(start: date, end: date, session: requests.Session | None = None) -> list[dict]:
    """Raw table A publications between start and end (inclusive)."""
    return _fetch_range(session, f"exchangerates/tables/{config.FX_TABLE}", start, end, "FX tables")


def fetch_gold_prices(start: date, end: date, session: requests.Session | None = None) -> list[dict]:
    """Raw gold prices (PLN per 1 g of 1000-fineness gold) between start and end (inclusive)."""
    return _fetch_range(session, "cenyzlota", start, end, "Gold prices")

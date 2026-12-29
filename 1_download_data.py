# STEP 1: download exchange rates and gold prices from the National Bank of Poland (NBP).
# The script looks at the last day saved in data/raw and downloads only the newer days.

from datetime import date, timedelta

import pandas as pd
import requests


def download_days(url, start):
    """Download all days from start until today. NBP gives at most 93 days at a time."""
    days = []
    while start <= date.today():
        end = min(start + timedelta(days=92), date.today())
        response = requests.get(f"{url}/{start}/{end}/?format=json", timeout=60)
        if response.status_code != 404:  # 404 means: nothing was published in these days
            response.raise_for_status()  # any other error stops the script
            days = days + response.json()
        start = end + timedelta(days=1)
    return days


# Exchange rates
rates = pd.read_csv("data/raw/exchange_rates.csv")
next_day = date.fromisoformat(rates["date"].max()) + timedelta(days=1)
new_days = download_days("https://api.nbp.pl/api/exchangerates/tables/A", next_day)

if len(new_days) > 0:
    new_rates = pd.json_normalize(new_days, record_path="rates", meta="effectiveDate")
    new_rates = new_rates.rename(columns={"effectiveDate": "date"})
    rates = pd.concat([rates, new_rates[["date", "code", "mid"]]])
    rates.to_csv("data/raw/exchange_rates.csv", index=False)

print("Exchange rates - new days:", len(new_days), "- last day:", rates["date"].max())


# Gold prices
gold = pd.read_csv("data/raw/gold_prices.csv")
next_day = date.fromisoformat(gold["date"].max()) + timedelta(days=1)
new_days = download_days("https://api.nbp.pl/api/cenyzlota", next_day)

if len(new_days) > 0:
    new_gold = pd.DataFrame(new_days)
    new_gold = new_gold.rename(columns={"data": "date", "cena": "price_pln_per_g"})
    gold = pd.concat([gold, new_gold])
    gold.to_csv("data/raw/gold_prices.csv", index=False)

print("Gold prices - new days:", len(new_days), "- last day:", gold["date"].max())

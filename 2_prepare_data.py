# STEP 2: clean the downloaded files with pandas and save the tables used by Power BI.

import pandas as pd

MAJORS = ["EUR", "USD", "CHF", "GBP"]
GRAMS_IN_OUNCE = 31.1034768  # gold is traded in troy ounces

# 1. Read the files from data/raw ("mid" is the average NBP rate: how many PLN for 1 unit)
rates = pd.read_csv("data/raw/exchange_rates.csv", parse_dates=["date"])
gold = pd.read_csv("data/raw/gold_prices.csv", parse_dates=["date"])
names = pd.read_csv("data/raw/currency_names.csv")

# 2. Clean: in January and February 2002 NBP listed the euro more than once a day
rates = rates.drop_duplicates()
rates = rates.sort_values(["date", "code"])
last_day = rates["date"].max()

# 3. Check: if something is wrong, the script stops here and saves nothing
assert (rates["mid"] > 0).all(), "Some exchange rates are missing or wrong"
assert (gold["price_pln_per_g"] > 0).all(), "Some gold prices are missing or wrong"
assert not rates.duplicated(["date", "code"]).any(), "A currency has two different rates on one day"
assert last_day > pd.Timestamp.today() - pd.Timedelta(days=7), "The data is older than a week"

# 4. Daily change: each rate compared with the previous working day
rates["daily_change"] = rates.groupby("code")["mid"].pct_change().round(6)

# 5. Yearly change: the last rate of the year compared with the last rate of the year before
rates["year"] = rates["date"].dt.year
yearly = rates.groupby(["code", "year"], as_index=False)["mid"].last()
yearly = yearly.rename(columns={"mid": "last_rate"})
yearly["yearly_change"] = yearly.groupby("code")["last_rate"].pct_change().round(6)

# 6. Gold price in US dollars
usd = rates[rates["code"] == "USD"]
usd = usd[["date", "mid"]].rename(columns={"mid": "usd_rate"})
gold = gold.merge(usd, on="date", how="left")
gold["usd_rate"] = gold["usd_rate"].ffill()  # no dollar rate that day: use the last known one
gold["price_usd_per_g"] = (gold["price_pln_per_g"] / gold["usd_rate"]).round(4)
gold["price_usd_per_troy_oz"] = (gold["price_usd_per_g"] * GRAMS_IN_OUNCE).round(2)

# 7. List of currencies: the name, is it still quoted by NBP, is it one of the four majors
currencies = rates.groupby("code", as_index=False)["date"].max()
currencies = currencies.rename(columns={"date": "last_date"})
currencies = currencies.merge(names, on="code", how="left")
currencies["name_en"] = currencies["name_en"].fillna(currencies["code"])  # name not known yet
currencies["is_active"] = currencies["last_date"] == last_day
currencies["is_major"] = currencies["code"].isin(MAJORS)

# 8. The four majors side by side, one column per currency (for the chart on my website)
major_rates = rates.pivot(index="date", columns="code", values="mid")
major_rates = major_rates[MAJORS]

# 9. Save the tables
rates[["date", "code", "mid", "daily_change"]].to_csv("data/clean/daily_rates.csv", index=False)
yearly.to_csv("data/clean/yearly_change.csv", index=False)
gold.to_csv("data/clean/gold.csv", index=False)
currencies[["code", "name_en", "is_active", "is_major"]].to_csv("data/clean/currencies.csv", index=False)
major_rates.to_csv("data/clean/major_rates.csv")

print("Saved", len(rates), "exchange rates and", len(gold), "gold prices. Last day:", last_day.date())

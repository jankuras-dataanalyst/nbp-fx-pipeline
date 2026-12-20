import json

import pandas as pd
import pytest

from nbp_pipeline import export, load, reference


def test_upsert_is_idempotent(tmp_path, fx_frame):
    load.upsert_fx(fx_frame, tmp_path)
    load.upsert_fx(fx_frame, tmp_path)  # loading the same data twice
    stored = load.read_fx(tmp_path)

    assert len(stored) == len(fx_frame)
    pd.testing.assert_frame_equal(stored, fx_frame, check_dtype=False)


def test_fx_is_partitioned_by_year(tmp_path, fx_frame):
    shifted = fx_frame.assign(date=fx_frame["date"] - pd.DateOffset(years=1))
    load.upsert_fx(pd.concat([shifted, fx_frame]), tmp_path)
    assert sorted(p.name for p in tmp_path.glob("*.csv")) == ["fx_rates_2023.csv", "fx_rates_2024.csv"]


def test_gold_roundtrip(tmp_path, gold_frame):
    path = tmp_path / "gold.csv"
    load.upsert_gold(gold_frame, path)
    load.upsert_gold(gold_frame.tail(1), path)
    assert len(load.read_gold(path)) == 3


def test_new_currency_codes_are_registered(tmp_path):
    path = tmp_path / "currencies.csv"
    pd.DataFrame({"code": ["EUR"], "name_en": ["Euro"], "name_pl": ["euro"]}).to_csv(path, index=False)

    added = reference.register_new_codes({"EUR", "XYZ"}, {"XYZ": "nowa waluta"}, path)

    assert added == ["XYZ"]
    assert reference.read_currencies(path)["code"].tolist() == ["EUR", "XYZ"]
    assert reference.register_new_codes({"EUR", "XYZ"}, {}, path) == []


@pytest.fixture
def con(fx_frame, gold_frame, currencies):
    return export.connect(fx_frame, gold_frame, currencies)


def test_latest_rates_model(con):
    latest = export.run_model(con, "02_latest_rates.sql").set_index("code")
    eur = latest.loc["EUR"]
    assert str(eur["date"].date()) == "2024-01-04"
    assert eur["mid"] == pytest.approx(4.32)
    assert eur["change_1d"] == pytest.approx(4.32 / 4.31 - 1)
    assert list(latest.index[:4]) == sorted(["CHF", "EUR", "GBP", "USD"])  # majors first


def test_gold_model_converts_currency(con):
    gold = export.run_model(con, "05_gold_prices.sql")
    assert gold.loc[0, "price_usd_per_g"] == pytest.approx(250.10 / 4.00)


def test_dim_currency_flags(con):
    dim = export.run_model(con, "01_dim_currency.sql").set_index("code")
    assert dim.loc["EUR", "is_major"] and not dim.loc["AUD", "is_major"]
    assert dim["is_active"].all()


def test_build_exports_writes_valid_json(tmp_path, con):
    export.build_exports(con, tmp_path)
    for name in ["latest_rates", "fx_major_daily", "gold_daily", "fx_major_volatility_30d"]:
        data = json.loads((tmp_path / "site" / f"{name}.json").read_text(encoding="utf-8"))
        assert data
    assert (tmp_path / "fact_fx_daily.csv").exists()

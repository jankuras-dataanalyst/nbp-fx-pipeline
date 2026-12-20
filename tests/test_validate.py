from datetime import date

import pytest

from nbp_pipeline import transform, validate
from nbp_pipeline.errors import DataValidationError, StaleDataError

TODAY = date(2024, 1, 10)


def test_valid_data_passes(fx_frame, gold_frame):
    validate.validate_fx(fx_frame, transform.empty_fx(), TODAY)
    validate.validate_gold(gold_frame, transform.empty_gold(), TODAY)


def test_non_positive_rate_fails(fx_frame):
    fx_frame.loc[0, "mid"] = 0
    with pytest.raises(DataValidationError, match="non-positive"):
        validate.validate_fx(fx_frame, transform.empty_fx(), TODAY)


def test_future_date_fails(fx_frame):
    with pytest.raises(DataValidationError, match="future"):
        validate.validate_fx(fx_frame, transform.empty_fx(), date(2024, 1, 3))


def test_overlap_with_stored_data_fails(fx_frame):
    with pytest.raises(DataValidationError, match="overlaps"):
        validate.validate_fx(fx_frame, fx_frame, TODAY)


def test_missing_major_currency_fails(fx_frame):
    broken = fx_frame[~((fx_frame["code"] == "USD") & (fx_frame["date"] == "2024-01-03"))]
    with pytest.raises(DataValidationError, match="currenc"):
        validate.validate_fx(broken, transform.empty_fx(), TODAY)


def test_implausible_jump_fails(fx_frame):
    fx_frame.loc[(fx_frame["code"] == "EUR") & (fx_frame["date"] == "2024-01-04"), "mid"] = 8.0
    with pytest.raises(DataValidationError, match="implausible"):
        validate.validate_fx(fx_frame, transform.empty_fx(), TODAY)


def test_jump_between_stored_and_new_data_is_checked(fx_frame):
    stored = fx_frame[fx_frame["date"] < "2024-01-04"]
    new = fx_frame[fx_frame["date"] == "2024-01-04"].copy()
    new.loc[new["code"] == "CHF", "mid"] = 1.0
    with pytest.raises(DataValidationError, match="implausible"):
        validate.validate_fx(new, stored, TODAY)


def test_gold_jump_fails(gold_frame):
    gold_frame.loc[2, "price_pln_per_g"] = 500
    with pytest.raises(DataValidationError, match="implausible"):
        validate.validate_gold(gold_frame, transform.empty_gold(), TODAY)


def test_freshness():
    validate.check_freshness(date(2024, 1, 5), TODAY, "FX")
    with pytest.raises(StaleDataError):
        validate.check_freshness(date(2024, 1, 1), TODAY, "FX")
    with pytest.raises(StaleDataError):
        validate.check_freshness(None, TODAY, "FX")

import pytest

from nbp_pipeline import transform
from nbp_pipeline.errors import DataValidationError, SchemaChangedError

from .conftest import make_table


def test_flattens_tables_to_one_row_per_currency_per_day(fx_frame):
    assert list(fx_frame.columns) == transform.FX_COLUMNS
    assert len(fx_frame) == 3 * 14
    assert fx_frame["mid"].dtype == "float64"
    assert fx_frame.duplicated(["date", "code"]).sum() == 0


def test_legacy_format_is_supported_and_euro_repeats_collapsed():
    df = transform.fx_tables_to_frame([make_table("2002-01-02", "1/A/NBP/2002", legacy=True)])
    assert len(df) == 14
    assert (df["code"] == "EUR").sum() == 1


def test_conflicting_repeats_are_rejected():
    table = make_table("2002-01-02", "1/A/NBP/2002", legacy=True)
    table["rates"][-1]["mid"] = 9.99  # second EUR entry with a different rate
    with pytest.raises(DataValidationError):
        transform.fx_tables_to_frame([table])


def test_missing_key_raises_schema_error():
    table = make_table("2024-01-02", "001/A/NBP/2024")
    del table["rates"][0]["mid"]
    with pytest.raises(SchemaChangedError):
        transform.fx_tables_to_frame([table])


def test_record_without_any_name_field_raises_schema_error():
    table = make_table("2024-01-02", "001/A/NBP/2024")
    del table["rates"][0]["currency"]
    with pytest.raises(SchemaChangedError):
        transform.fx_tables_to_frame([table])


def test_currency_names_use_latest_current_format_name(raw_tables):
    raw_tables[-1]["rates"][0]["currency"] = "renamed"
    assert transform.currency_names(raw_tables)["EUR"] == "renamed"


def test_gold_transform(gold_frame):
    assert list(gold_frame.columns) == transform.GOLD_COLUMNS
    assert gold_frame["price_pln_per_g"].tolist() == [250.10, 251.40, 249.90]


def test_gold_schema_change_detected():
    with pytest.raises(SchemaChangedError):
        transform.gold_to_frame([{"date": "2024-01-02", "price": 250.0}])


def test_empty_input_gives_empty_frames():
    assert transform.fx_tables_to_frame([]).empty
    assert transform.gold_to_frame([]).empty

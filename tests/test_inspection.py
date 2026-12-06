import pandas as pd
import pytest

from app.services import inspection
from tests.helpers import SAMPLE_CSV


@pytest.fixture(scope="module")
def profile():
    return inspection.profile_dataframe(inspection.load_dataframe(SAMPLE_CSV))


def column(profile, name):
    return next(c for c in profile.columns if c.name == name)


def test_shape_duplicates_and_missing(profile):
    assert (profile.row_count, profile.column_count) == (20, 5)
    assert profile.duplicate_rows == 3
    assert profile.total_missing == 2
    assert column(profile, "Quantity").missing_count == 2
    assert column(profile, "Quantity").missing_pct == 10.0


def test_dtypes_are_stable_labels(profile):
    assert column(profile, "Quantity").dtype == "float64"
    assert column(profile, "Unit Price").dtype == "text"
    assert column(profile, "Product").dtype == "text"


def test_unique_counts_and_samples(profile):
    product = column(profile, "Product")
    assert product.unique_count == 6
    assert product.sample_values == ["Laptop", "Phone", "Headphones"]


def test_warns_about_numeric_text_dates_duplicates_and_missing(profile):
    text = " ".join(profile.warnings)
    assert "'Unit Price' is stored as text" in text
    assert "$45.00" in text
    assert "'Order Date' looks like dates but uses mixed formats" in text
    assert "3 rows are exact duplicates" in text
    assert "'Quantity' has 2 missing values" in text


def test_clean_dataframe_has_no_warnings():
    frame = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
    result = inspection.profile_dataframe(frame)
    assert result.warnings == []
    assert result.duplicate_rows == 0


def test_plain_numeric_text_is_not_flagged():
    frame = pd.DataFrame({"code": ["10", "20", "30"]})
    assert inspection.profile_dataframe(frame).warnings == []


def test_column_cap_and_flag():
    frame = pd.DataFrame({f"c{i}": [1, 2] for i in range(inspection.MAX_COLUMNS + 10)})
    result = inspection.profile_dataframe(frame)
    assert len(result.columns) == inspection.MAX_COLUMNS
    assert result.columns_truncated is True
    assert result.column_count == inspection.MAX_COLUMNS + 10


def test_long_sample_values_are_shortened():
    frame = pd.DataFrame({"note": ["x" * 200, "y"]})
    sample = inspection.profile_dataframe(frame).columns[0].sample_values[0]
    assert len(sample) == inspection.MAX_SAMPLE_CHARS


def test_load_xlsx(tmp_path):
    path = tmp_path / "t.xlsx"
    pd.DataFrame({"a": [1, 2]}).to_excel(path, index=False)
    assert inspection.load_dataframe(path).shape == (2, 1)


def test_load_rejects_unknown_extension(tmp_path):
    with pytest.raises(ValueError):
        inspection.load_dataframe(tmp_path / "x.txt")

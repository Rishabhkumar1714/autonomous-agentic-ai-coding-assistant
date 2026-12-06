"""Guards the synthetic dataset and its expected results.

The reference implementation below is deliberately independent of any code the agent
generates: it is what later phases will validate the agent's output against.
"""

import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"
RAW = SAMPLE_DIR / "sales_raw.csv"
EXPECTED = json.loads((SAMPLE_DIR / "sales_expected.json").read_text(encoding="utf-8"))


def strip_dollar(prices: pd.Series) -> pd.Series:
    return prices.astype(str).str.replace("$", "", regex=False).astype(float)


def reference_clean(raw: pd.DataFrame) -> pd.DataFrame:
    frame = raw.drop_duplicates().copy()
    frame["Quantity"] = pd.to_numeric(frame["Quantity"], errors="coerce")
    frame = frame.dropna(subset=["Quantity"])
    frame["Unit Price"] = strip_dollar(frame["Unit Price"])
    frame["Order Date"] = pd.to_datetime(frame["Order Date"], format="mixed")
    frame["Revenue"] = frame["Quantity"] * frame["Unit Price"]
    return frame


@pytest.fixture(scope="module")
def raw():
    return pd.read_csv(RAW)


def test_generator_reproduces_committed_csv():
    spec = importlib.util.spec_from_file_location("gen", SAMPLE_DIR / "generate_sales_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert RAW.read_text(encoding="utf-8") == module.build_csv_text()


def test_raw_facts_match_expected(raw):
    expected = EXPECTED["raw"]
    assert len(raw) == expected["rows"]
    assert raw.shape[1] == expected["columns"]
    assert int(raw.duplicated().sum()) == expected["duplicate_rows"]
    assert raw.isna().sum().to_dict() == expected["missing_by_column"]


def test_cleaned_results_match_independent_reference(raw):
    cleaned = reference_clean(raw)
    expected = EXPECTED["cleaned"]
    by_product = cleaned.groupby("Product")["Revenue"].sum()
    assert len(cleaned) == expected["rows"]
    assert cleaned["Revenue"].sum() == pytest.approx(expected["total_revenue"])
    assert by_product.idxmax() == expected["top_product"]
    assert by_product.max() == pytest.approx(expected["top_product_revenue"])
    assert by_product.to_dict() == pytest.approx(expected["revenue_by_product"])


def test_business_rule_changes_the_answer(raw):
    """Business rules must be explicit: imputing missing quantities with 1 changes the winner."""
    frame = raw.drop_duplicates().copy()
    frame["Quantity"] = pd.to_numeric(frame["Quantity"], errors="coerce").fillna(1)
    frame["Unit Price"] = strip_dollar(frame["Unit Price"])
    revenue = (frame["Quantity"] * frame["Unit Price"]).groupby(frame["Product"]).sum()
    assert revenue.idxmax() != EXPECTED["cleaned"]["top_product"]


def test_forgetting_dedup_is_detectable(raw):
    frame = raw.copy()
    frame["Quantity"] = pd.to_numeric(frame["Quantity"], errors="coerce")
    frame = frame.dropna(subset=["Quantity"])
    frame["Unit Price"] = strip_dollar(frame["Unit Price"])
    total = (frame["Quantity"] * frame["Unit Price"]).sum()
    assert total != pytest.approx(EXPECTED["cleaned"]["total_revenue"])


def test_naive_price_conversion_fails_like_a_real_bug(raw):
    """The error the agent will hit and self-debug in Phase 7."""
    with pytest.raises(ValueError):
        raw["Unit Price"].astype(float)

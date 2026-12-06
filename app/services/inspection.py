"""Deterministic dataset inspection (no LLM involved).

The agent's tools wrap these functions; they are also exposed directly by the API.
"""

import re
import warnings
from pathlib import Path

import pandas as pd

from app.schemas import ColumnProfile, DatasetProfile

MAX_COLUMNS = 50
MAX_SAMPLE_CHARS = 30
SAMPLE_COUNT = 3
TEXT_SHARE_THRESHOLD = 0.8  # share of values that must look numeric / date-like to warn

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_CURRENCY_NOISE = r"[,$\u20ac\u00a3\u20b9\s]"


def load_dataframe(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path)
    if suffix == ".xlsx":
        return pd.read_excel(path, engine="openpyxl")
    raise ValueError(f"Unsupported file type: {suffix}")


def _is_text(series: pd.Series) -> bool:
    return bool(pd.api.types.is_string_dtype(series))


def _dtype_label(series: pd.Series) -> str:
    return "text" if _is_text(series) else str(series.dtype)


def _short(value: object) -> str:
    text = str(value)
    return text if len(text) <= MAX_SAMPLE_CHARS else text[: MAX_SAMPLE_CHARS - 3] + "..."


def _profile_column(name: object, series: pd.Series) -> ColumnProfile:
    missing = int(series.isna().sum())
    total = len(series)
    samples = [_short(v) for v in series.dropna().drop_duplicates().head(SAMPLE_COUNT)]
    return ColumnProfile(
        name=str(name),
        dtype=_dtype_label(series),
        missing_count=missing,
        missing_pct=round(100 * missing / total, 1) if total else 0.0,
        unique_count=int(series.nunique(dropna=True)),
        sample_values=samples,
    )


def _text_column_warnings(name: object, series: pd.Series) -> list[str]:
    values = series.dropna().astype(str).str.strip()
    if values.empty:
        return []

    direct = pd.to_numeric(values, errors="coerce").notna()
    cleaned = pd.to_numeric(values.str.replace(_CURRENCY_NOISE, "", regex=True), errors="coerce")
    cleaned_ok = cleaned.notna()
    if cleaned_ok.mean() >= TEXT_SHARE_THRESHOLD:
        needs_cleaning = values[cleaned_ok & ~direct]
        if not needs_cleaning.empty:
            return [
                f"Column '{name}' is stored as text, but its values are numbers. "
                f"{len(needs_cleaning)} contain symbols (e.g. '{_short(needs_cleaning.iloc[0])}'). "
                "Strip the symbols and convert to a number before doing arithmetic."
            ]
        return []

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(values, errors="coerce", format="mixed")
    if parsed.notna().mean() >= TEXT_SHARE_THRESHOLD:
        is_iso = values.str.match(_ISO_DATE)
        if is_iso.any() and (~is_iso).any():
            odd = values[~is_iso].iloc[0]
            return [
                f"Column '{name}' looks like dates but uses mixed formats "
                f"(e.g. '{_short(values[is_iso].iloc[0])}' and '{_short(odd)}'). "
                "Parse it with a mixed-format date parser before using it."
            ]
    return []


def profile_dataframe(df: pd.DataFrame) -> DatasetProfile:
    shown = list(df.columns)[:MAX_COLUMNS]
    columns = [_profile_column(name, df[name]) for name in shown]

    notes: list[str] = []
    for name in shown:
        if _is_text(df[name]):
            notes.extend(_text_column_warnings(name, df[name]))
    duplicates = int(df.duplicated().sum())
    if duplicates:
        notes.append(f"{duplicates} rows are exact duplicates of an earlier row.")
    for column in columns:
        if column.missing_count:
            notes.append(
                f"Column '{column.name}' has {column.missing_count} missing values "
                f"({column.missing_pct}%)."
            )

    return DatasetProfile(
        row_count=int(df.shape[0]),
        column_count=int(df.shape[1]),
        duplicate_rows=duplicates,
        total_missing=int(df.isna().sum().sum()),
        columns=columns,
        columns_truncated=df.shape[1] > MAX_COLUMNS,
        warnings=notes,
    )

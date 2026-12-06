"""Pydantic request/response models shared across the API."""

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    environment: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: list[dict[str, Any]] | None = None


class ErrorResponse(BaseModel):
    """Every error returned by the API has this shape."""

    error: ErrorDetail


class LLMPingResponse(BaseModel):
    status: str
    provider: str
    model: str
    available_models: list[str]
    generation: str | None = None


class UploadResponse(BaseModel):
    file_id: str
    filename: str
    size_bytes: int
    rows: int
    columns: int
    column_names: list[str]


class ColumnProfile(BaseModel):
    name: str
    dtype: str
    missing_count: int
    missing_pct: float
    unique_count: int
    sample_values: list[str]


class DatasetProfile(BaseModel):
    row_count: int
    column_count: int
    duplicate_rows: int
    total_missing: int
    columns: list[ColumnProfile]
    columns_truncated: bool = False
    warnings: list[str]


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class ToolCallRecord(BaseModel):
    name: str
    args: dict[str, Any]


class AskResponse(BaseModel):
    answer: str | None
    tool_calls: list[ToolCallRecord]
    rounds: int
    truncated: bool

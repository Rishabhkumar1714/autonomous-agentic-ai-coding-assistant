"""Pydantic request/response models shared across the API."""

from typing import Any

from pydantic import BaseModel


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

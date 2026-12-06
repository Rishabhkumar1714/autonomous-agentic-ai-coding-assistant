"""Safe handling of uploaded datasets.

Rules enforced here:
* only .csv and .xlsx are accepted;
* size is capped while reading, not after;
* the content must really look like the claimed type and must parse with pandas;
* files are stored under a server-generated random id, never the client's file name;
* later lookups go through ``resolve_upload(file_id)``: callers never build paths.
"""

import io
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from fastapi import UploadFile

from app.config import Settings, get_settings
from app.errors import AppError

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
FILE_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
XLSX_MAGIC = b"PK\x03\x04"  # .xlsx files are zip archives
CHUNK_SIZE = 64 * 1024


@dataclass(frozen=True)
class StoredUpload:
    file_id: str
    filename: str
    size_bytes: int
    path: Path
    rows: int
    columns: int
    column_names: list[str]


def sanitize_filename(name: str | None) -> str:
    """Keep only the final path component and drop control characters."""
    base = Path((name or "").replace("\\", "/")).name
    cleaned = "".join(ch for ch in base if ch.isprintable()).strip()
    return cleaned[:100] or "upload"


def _read_limited(upload: UploadFile, max_bytes: int) -> bytes:
    data = bytearray()
    while chunk := upload.file.read(CHUNK_SIZE):
        data.extend(chunk)
        if len(data) > max_bytes:
            limit_mb = max_bytes // (1024 * 1024)
            raise AppError(413, "file_too_large", f"File exceeds the {limit_mb} MB limit.")
    if not data:
        raise AppError(400, "empty_file", "The uploaded file is empty.")
    return bytes(data)


def _parse(content: bytes, extension: str) -> pd.DataFrame:
    if extension == ".xlsx":
        if not content.startswith(XLSX_MAGIC):
            raise AppError(
                422, "invalid_file_content", "File content is not a valid .xlsx workbook."
            )
        reader = lambda: pd.read_excel(io.BytesIO(content), engine="openpyxl")  # noqa: E731
    else:
        if b"\x00" in content:
            raise AppError(422, "invalid_file_content", "File content is not a text CSV.")
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise AppError(422, "invalid_file_content", "CSV files must be UTF-8 encoded.") from exc
        reader = lambda: pd.read_csv(io.BytesIO(content))  # noqa: E731

    try:
        frame = reader()
    except Exception as exc:
        raise AppError(422, "unreadable_file", "The file could not be parsed as a table.") from exc
    if frame.shape[0] == 0 or frame.shape[1] == 0:
        raise AppError(422, "empty_dataset", "The file contains no data rows.")
    return frame


def save_upload(upload: UploadFile, settings: Settings | None = None) -> StoredUpload:
    settings = settings or get_settings()
    filename = sanitize_filename(upload.filename)
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise AppError(415, "unsupported_file_type", "Only .csv and .xlsx files are supported.")

    content = _read_limited(upload, settings.max_upload_mb * 1024 * 1024)
    frame = _parse(content, extension)

    settings.ensure_directories()
    file_id = uuid.uuid4().hex
    path = settings.upload_dir / f"{file_id}{extension}"
    path.write_bytes(content)

    return StoredUpload(
        file_id=file_id,
        filename=filename,
        size_bytes=len(content),
        path=path,
        rows=int(frame.shape[0]),
        columns=int(frame.shape[1]),
        column_names=[str(c) for c in frame.columns],
    )


def resolve_upload(file_id: str, settings: Settings | None = None) -> Path:
    """Turn a file id into a path inside the upload directory, or raise."""
    settings = settings or get_settings()
    if not FILE_ID_PATTERN.fullmatch(file_id):
        raise AppError(400, "invalid_file_id", "file_id must be a 32-character lowercase hex id.")
    for extension in sorted(ALLOWED_EXTENSIONS):
        candidate = (settings.upload_dir / f"{file_id}{extension}").resolve()
        if candidate.parent == settings.upload_dir.resolve() and candidate.is_file():
            return candidate
    raise AppError(404, "file_not_found", "No uploaded file with that id.")

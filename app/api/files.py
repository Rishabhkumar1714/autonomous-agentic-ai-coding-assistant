from fastapi import APIRouter, UploadFile

from app.schemas import UploadResponse
from app.services import storage

router = APIRouter(tags=["files"])


@router.post("/upload", response_model=UploadResponse, status_code=201)
def upload(file: UploadFile) -> UploadResponse:
    """Upload a CSV or Excel (.xlsx) dataset. Returns a file_id to use in later calls."""
    stored = storage.save_upload(file)
    return UploadResponse(
        file_id=stored.file_id,
        filename=stored.filename,
        size_bytes=stored.size_bytes,
        rows=stored.rows,
        columns=stored.columns,
        column_names=stored.column_names,
    )

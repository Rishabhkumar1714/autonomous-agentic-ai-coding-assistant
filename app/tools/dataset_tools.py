"""LangChain tools the agent can call to look at an uploaded dataset.

Security note: the model never supplies a file path. It passes a ``file_id`` that is
validated and resolved by the storage layer, so it can only reach files that were uploaded.
"""

import json
import logging

from langchain_core.tools import tool

from app.errors import AppError
from app.services import inspection
from app.services.storage import resolve_upload

logger = logging.getLogger(__name__)

MAX_PREVIEW_ROWS = 20


def _error(message: str) -> str:
    return json.dumps({"error": message})


@tool
def inspect_dataset(file_id: str) -> str:
    """Profile an uploaded dataset: row and column counts, column types, missing values,
    duplicate rows and data-quality warnings. Call this before writing any analysis code.
    `file_id` is the id returned when the file was uploaded."""
    try:
        frame = inspection.load_dataframe(resolve_upload(file_id))
        return inspection.profile_dataframe(frame).model_dump_json()
    except AppError as exc:
        return _error(exc.message)
    except Exception:
        logger.exception("inspect_dataset failed")
        return _error("The dataset could not be read.")


@tool
def preview_dataset(file_id: str, rows: int = 5) -> str:
    """Return the first rows of an uploaded dataset (at most 20) as a list of records.
    `file_id` is the id returned when the file was uploaded."""
    try:
        frame = inspection.load_dataframe(resolve_upload(file_id))
        count = max(1, min(rows, MAX_PREVIEW_ROWS))
        return frame.head(count).to_json(orient="records", date_format="iso")
    except AppError as exc:
        return _error(exc.message)
    except Exception:
        logger.exception("preview_dataset failed")
        return _error("The dataset could not be read.")


DATASET_TOOLS = [inspect_dataset, preview_dataset]

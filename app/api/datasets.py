from fastapi import APIRouter

from app.errors import AppError
from app.schemas import AskRequest, AskResponse, DatasetProfile, ToolCallRecord
from app.services import inspection, tool_calling
from app.services import llm as llm_service
from app.services.storage import resolve_upload

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.get("/{file_id}/inspect", response_model=DatasetProfile)
def inspect(file_id: str) -> DatasetProfile:
    """Deterministic profile of an uploaded dataset (no LLM involved)."""
    path = resolve_upload(file_id)
    try:
        return inspection.profile_dataframe(inspection.load_dataframe(path))
    except Exception as exc:
        raise AppError(422, "unreadable_file", "The dataset could not be read.") from exc


@router.post("/{file_id}/ask", response_model=AskResponse)
def ask(file_id: str, body: AskRequest) -> AskResponse:
    """Ask a question about a dataset. The model decides which tools to call (bounded)."""
    resolve_upload(file_id)  # 400/404 before touching the LLM
    try:
        llm_service.ping_llm()
        result = tool_calling.run_tool_calling(body.question, file_id)
    except llm_service.LLMUnavailableError as exc:
        raise AppError(503, "llm_unavailable", str(exc)) from exc
    except llm_service.LLMGenerationError as exc:
        raise AppError(502, "llm_error", str(exc)) from exc
    return AskResponse(
        answer=result.answer,
        tool_calls=[ToolCallRecord(**call) for call in result.tool_calls],
        rounds=result.rounds,
        truncated=result.truncated,
    )

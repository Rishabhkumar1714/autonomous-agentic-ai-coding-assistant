from fastapi import APIRouter

from app.errors import AppError
from app.schemas import LLMPingResponse
from app.services import llm as llm_service

router = APIRouter(prefix="/llm", tags=["llm"])


@router.get("/ping", response_model=LLMPingResponse)
def ping(generate: bool = False) -> LLMPingResponse:
    """Check that Ollama is reachable and the model is installed.

    Add ``?generate=true`` to also run one tiny generation (slower: loads the model).
    """
    try:
        return llm_service.ping_llm(generate=generate)
    except llm_service.LLMUnavailableError as exc:
        raise AppError(503, "llm_unavailable", str(exc)) from exc
    except llm_service.LLMGenerationError as exc:
        raise AppError(502, "llm_error", str(exc)) from exc

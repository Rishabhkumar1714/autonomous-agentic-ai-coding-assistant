"""LLM access: one place that knows how to build and check the Ollama chat model."""

import logging

import ollama
from langchain_ollama import ChatOllama

from app.config import Settings, get_settings
from app.schemas import LLMPingResponse

logger = logging.getLogger(__name__)

PING_PROMPT = "Reply with exactly one word: pong"


class LLMUnavailableError(Exception):
    """Ollama is unreachable or the configured model is not installed."""


class LLMGenerationError(Exception):
    """Ollama is up but generating a reply failed."""


def get_llm(settings: Settings | None = None) -> ChatOllama:
    """Build the chat model from settings. Construction does not contact the server."""
    settings = settings or get_settings()
    return ChatOllama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=settings.llm_temperature,
        client_kwargs={"timeout": settings.llm_timeout_seconds},
    )


def _with_tag(name: str) -> str:
    """Ollama treats 'llama3.2' and 'llama3.2:latest' as the same model."""
    return name if ":" in name else f"{name}:latest"


def list_local_models(settings: Settings | None = None) -> list[str]:
    settings = settings or get_settings()
    try:
        response = ollama.Client(host=settings.ollama_base_url, timeout=5.0).list()
    except Exception as exc:
        raise LLMUnavailableError(
            f"Cannot reach Ollama at {settings.ollama_base_url}. "
            "Start the Ollama app (or run 'ollama serve') and try again."
        ) from exc
    return [m.model for m in response.models if m.model]


def ping_llm(generate: bool = False, settings: Settings | None = None) -> LLMPingResponse:
    """Check the server and the model; optionally run one tiny generation."""
    settings = settings or get_settings()
    models = list_local_models(settings)
    if _with_tag(settings.ollama_model) not in {_with_tag(m) for m in models}:
        raise LLMUnavailableError(
            f"Model '{settings.ollama_model}' is not installed. "
            f"Run: ollama pull {settings.ollama_model}"
        )

    generation = None
    if generate:
        try:
            reply = get_llm(settings).invoke(PING_PROMPT)
        except Exception as exc:
            logger.exception("LLM generation failed")
            raise LLMGenerationError("The model did not return a reply.") from exc
        generation = str(reply.content).strip()[:200]

    return LLMPingResponse(
        status="ok",
        provider=settings.llm_provider,
        model=settings.ollama_model,
        available_models=models,
        generation=generation,
    )

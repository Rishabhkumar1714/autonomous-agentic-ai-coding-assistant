"""LLM tests use mocks: no Ollama server is needed (see the live_llm test at the bottom)."""

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app
from app.services import llm as llm_service


class FakeReply:
    content = "  pong \n"


class FakeLLM:
    def invoke(self, prompt):
        return FakeReply()


class BrokenLLM:
    def invoke(self, prompt):
        raise RuntimeError("model crashed")


@pytest.fixture
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


def test_get_llm_uses_settings(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "llama3.2:3b")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://example.invalid:1234")
    monkeypatch.setenv("LLM_TEMPERATURE", "0.3")
    model = llm_service.get_llm(Settings())
    assert model.model == "llama3.2:3b"
    assert model.base_url == "http://example.invalid:1234"
    assert model.temperature == 0.3


def test_ping_ok_when_model_installed(client, monkeypatch):
    monkeypatch.setattr(llm_service, "list_local_models", lambda settings=None: ["llama3.1:8b"])
    response = client.get("/llm/ping")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model"] == "llama3.1:8b"
    assert body["generation"] is None


def test_model_without_tag_matches_latest(client, monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "llama3.2")
    get_settings.cache_clear()  # settings are cached: pick up the new env value
    monkeypatch.setattr(llm_service, "list_local_models", lambda settings=None: ["llama3.2:latest"])
    assert client.get("/llm/ping").status_code == 200


def test_ping_503_when_model_missing_with_pull_hint(client, monkeypatch):
    monkeypatch.setattr(llm_service, "list_local_models", lambda settings=None: ["other:7b"])
    response = client.get("/llm/ping")
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "llm_unavailable"
    assert "ollama pull llama3.1:8b" in error["message"]


def test_ping_503_when_server_unreachable(client, monkeypatch):
    def unreachable(settings=None):
        raise llm_service.LLMUnavailableError("Cannot reach Ollama")

    monkeypatch.setattr(llm_service, "list_local_models", unreachable)
    response = client.get("/llm/ping")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_unavailable"


def test_list_local_models_wraps_connection_errors(monkeypatch):
    # Port 9 (discard) on localhost: nothing listens, so the connection is refused.
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:9")
    with pytest.raises(llm_service.LLMUnavailableError, match="Cannot reach Ollama"):
        llm_service.list_local_models(Settings())


def test_ping_generate_returns_trimmed_reply(client, monkeypatch):
    monkeypatch.setattr(llm_service, "list_local_models", lambda settings=None: ["llama3.1:8b"])
    monkeypatch.setattr(llm_service, "get_llm", lambda settings=None: FakeLLM())
    response = client.get("/llm/ping", params={"generate": "true"})
    assert response.status_code == 200
    assert response.json()["generation"] == "pong"


def test_ping_generate_failure_is_502(client, monkeypatch):
    monkeypatch.setattr(llm_service, "list_local_models", lambda settings=None: ["llama3.1:8b"])
    monkeypatch.setattr(llm_service, "get_llm", lambda settings=None: BrokenLLM())
    response = client.get("/llm/ping", params={"generate": "true"})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "llm_error"
    assert "crashed" not in response.text  # internal error text is not leaked


@pytest.mark.live_llm
def test_live_ollama_roundtrip():
    result = llm_service.ping_llm(generate=True)
    assert result.status == "ok"
    assert result.generation

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import llm as llm_service
from app.services import tool_calling
from tests.helpers import upload_sample


@pytest.fixture
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


def test_inspect_endpoint_returns_profile(client):
    file_id = upload_sample(client)
    response = client.get(f"/datasets/{file_id}/inspect")
    assert response.status_code == 200
    body = response.json()
    assert (body["row_count"], body["column_count"], body["duplicate_rows"]) == (20, 5, 3)
    assert any("Unit Price" in w for w in body["warnings"])


def test_inspect_unknown_id_is_404(client):
    response = client.get(f"/datasets/{'0' * 32}/inspect")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "file_not_found"


def test_inspect_malformed_id_is_400(client):
    response = client.get("/datasets/not-a-valid-id/inspect")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_file_id"


def test_ask_returns_tool_trace(client, monkeypatch):
    file_id = upload_sample(client)
    monkeypatch.setattr(llm_service, "ping_llm", lambda *a, **k: None)
    fake = tool_calling.ToolCallingResult(
        answer="3 duplicates",
        tool_calls=[{"name": "inspect_dataset", "args": {"file_id": file_id}}],
        rounds=1,
    )
    monkeypatch.setattr(tool_calling, "run_tool_calling", lambda *a, **k: fake)
    response = client.post(f"/datasets/{file_id}/ask", json={"question": "duplicates?"})
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "3 duplicates"
    assert body["tool_calls"][0]["name"] == "inspect_dataset"
    assert (body["rounds"], body["truncated"]) == (1, False)


def test_ask_unknown_file_never_reaches_the_llm(client, monkeypatch):
    def explode(*a, **k):
        raise AssertionError("LLM must not be contacted")

    monkeypatch.setattr(llm_service, "ping_llm", explode)
    response = client.post(f"/datasets/{'0' * 32}/ask", json={"question": "q"})
    assert response.status_code == 404


def test_ask_503_when_llm_unavailable(client, monkeypatch):
    file_id = upload_sample(client)

    def down(*a, **k):
        raise llm_service.LLMUnavailableError("Cannot reach Ollama")

    monkeypatch.setattr(llm_service, "ping_llm", down)
    response = client.post(f"/datasets/{file_id}/ask", json={"question": "q"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_unavailable"


def test_ask_502_when_generation_fails(client, monkeypatch):
    file_id = upload_sample(client)
    monkeypatch.setattr(llm_service, "ping_llm", lambda *a, **k: None)

    def fail(*a, **k):
        raise llm_service.LLMGenerationError("The model did not complete the request.")

    monkeypatch.setattr(tool_calling, "run_tool_calling", fail)
    response = client.post(f"/datasets/{file_id}/ask", json={"question": "q"})
    assert response.status_code == 502


@pytest.mark.parametrize("question", ["", "x" * 501])
def test_ask_rejects_bad_questions(client, question):
    file_id = upload_sample(client)
    response = client.post(f"/datasets/{file_id}/ask", json={"question": question})
    assert response.status_code == 422

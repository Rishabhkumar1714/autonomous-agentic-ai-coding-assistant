from fastapi.testclient import TestClient

from app import __version__
from app.main import create_app


def test_health_returns_ok():
    with TestClient(create_app()) as client:
        response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == __version__
    assert body["environment"] == "testing"


def test_startup_creates_data_directories():
    from app.config import get_settings

    with TestClient(create_app()):
        settings = get_settings()
        assert settings.upload_dir.is_dir()
        assert settings.output_dir.is_dir()


def test_unknown_route_returns_structured_404():
    with TestClient(create_app()) as client:
        response = client.get("/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"

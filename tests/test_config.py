import pytest
from pydantic import ValidationError

from app.config import Settings, get_settings


def test_defaults_match_project_spec(monkeypatch):
    monkeypatch.delenv("MAX_ATTEMPTS", raising=False)
    settings = Settings()
    assert settings.max_attempts == 3
    assert settings.ollama_model == "llama3.1:8b"
    assert settings.llm_temperature == 0.0
    assert settings.llm_timeout_seconds == 120


def test_env_override(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "llama3.2:3b")
    monkeypatch.setenv("MAX_ATTEMPTS", "5")
    settings = Settings()
    assert settings.ollama_model == "llama3.2:3b"
    assert settings.max_attempts == 5


@pytest.mark.parametrize("bad_value", ["0", "11", "-1"])
def test_max_attempts_is_bounded(monkeypatch, bad_value):
    monkeypatch.setenv("MAX_ATTEMPTS", bad_value)
    with pytest.raises(ValidationError):
        Settings()


def test_invalid_environment_rejected(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "staging-ish")
    with pytest.raises(ValidationError):
        Settings()


def test_ensure_directories_creates_runtime_folders():
    settings = get_settings()
    settings.ensure_directories()
    assert settings.upload_dir.is_dir()
    assert settings.output_dir.is_dir()
    assert settings.checkpoint_db_path.parent == settings.data_dir


def test_get_settings_is_cached():
    assert get_settings() is get_settings()

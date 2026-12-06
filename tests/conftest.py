import os

import pytest

from app.config import get_settings


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch, tmp_path):
    """Every test gets fresh settings and a throwaway data directory."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ENVIRONMENT", "testing")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def pytest_collection_modifyitems(config, items):
    """Tests marked live_llm need a real Ollama server: opt in with RUN_LIVE_LLM=1."""
    if os.getenv("RUN_LIVE_LLM") == "1":
        return
    skip_live = pytest.mark.skip(reason="needs Ollama; set RUN_LIVE_LLM=1 to run")
    for item in items:
        if "live_llm" in item.keywords:
            item.add_marker(skip_live)

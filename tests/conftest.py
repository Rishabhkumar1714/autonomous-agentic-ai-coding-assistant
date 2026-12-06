import os

import pytest

from app.config import Settings, get_settings


@pytest.fixture(autouse=True)
def _isolated_settings(request, monkeypatch, tmp_path):
    """Every test gets fresh settings and a throwaway data directory.

    Normal tests must not depend on the developer's own `.env` or shell variables, so both
    are ignored. Tests marked `live_llm` talk to the real Ollama and keep the real settings.
    """
    is_live = request.node.get_closest_marker("live_llm") is not None
    if not is_live:
        monkeypatch.setitem(Settings.model_config, "env_file", None)
        for field_name in Settings.model_fields:
            monkeypatch.delenv(field_name.upper(), raising=False)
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
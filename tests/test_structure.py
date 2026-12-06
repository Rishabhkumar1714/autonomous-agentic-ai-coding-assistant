"""Guards the agreed project layout so later phases cannot silently break it."""

import importlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

SUBPACKAGES = [
    "app.api",
    "app.agents",
    "app.nodes",
    "app.tools",
    "app.security",
    "app.services",
    "app.memory",
    "app.prompts",
    "app.utils",
]
TOP_LEVEL_DIRS = ["frontend", "tests", "sandbox", "sample_data", "docs", "benchmarks"]


@pytest.mark.parametrize("module", SUBPACKAGES)
def test_subpackages_import(module):
    importlib.import_module(module)


@pytest.mark.parametrize("directory", TOP_LEVEL_DIRS)
def test_top_level_directories_exist(directory):
    assert (ROOT / directory).is_dir()


def test_architecture_diagram_is_in_docs():
    assert (ROOT / "docs" / "architecture.png").is_file()


def test_env_example_has_no_real_secrets():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "sk-" not in text and "api_key=" not in text.lower()

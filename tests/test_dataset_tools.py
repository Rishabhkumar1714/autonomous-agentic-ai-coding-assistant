import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.tools import DATASET_TOOLS, inspect_dataset, preview_dataset
from tests.helpers import upload_sample


@pytest.fixture
def file_id():
    with TestClient(create_app()) as client:
        yield upload_sample(client)


def test_tools_are_described_for_the_model():
    names = {t.name for t in DATASET_TOOLS}
    assert names == {"inspect_dataset", "preview_dataset"}
    for t in DATASET_TOOLS:
        assert t.description
        assert "file_id" in t.args


def test_inspect_dataset_returns_profile_json(file_id):
    result = json.loads(inspect_dataset.invoke({"file_id": file_id}))
    assert result["row_count"] == 20
    assert result["duplicate_rows"] == 3


def test_preview_dataset_returns_requested_rows(file_id):
    rows = json.loads(preview_dataset.invoke({"file_id": file_id, "rows": 3}))
    assert len(rows) == 3
    assert rows[0]["Product"] == "Laptop"


def test_preview_is_capped_at_20_rows(file_id):
    rows = json.loads(preview_dataset.invoke({"file_id": file_id, "rows": 500}))
    assert len(rows) == 20


def test_preview_minimum_is_one_row(file_id):
    rows = json.loads(preview_dataset.invoke({"file_id": file_id, "rows": 0}))
    assert len(rows) == 1


@pytest.mark.parametrize("bad_id", ["../../etc/passwd", "short", "0" * 32])
def test_bad_file_ids_return_error_json_not_exceptions(bad_id):
    for tool in DATASET_TOOLS:
        result = json.loads(tool.invoke({"file_id": bad_id}))
        assert "error" in result

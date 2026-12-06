import io

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.errors import AppError
from app.main import create_app
from app.services.storage import resolve_upload, sanitize_filename

CSV = b"Order ID,Product,Quantity\n1,Laptop,2\n2,Mouse,5\n"


@pytest.fixture
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


def post(client, name, content, content_type="application/octet-stream"):
    return client.post("/upload", files={"file": (name, content, content_type)})


def xlsx_bytes():
    buffer = io.BytesIO()
    pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]}).to_excel(buffer, index=False)
    return buffer.getvalue()


def error_code(response):
    return response.json()["error"]["code"]


def test_valid_csv(client):
    response = post(client, "sales.csv", CSV)
    assert response.status_code == 201
    body = response.json()
    assert (body["rows"], body["columns"]) == (2, 3)
    assert body["column_names"] == ["Order ID", "Product", "Quantity"]
    assert body["filename"] == "sales.csv"
    assert len(body["file_id"]) == 32


def test_valid_xlsx(client):
    response = post(client, "data.xlsx", xlsx_bytes())
    assert response.status_code == 201
    assert (response.json()["rows"], response.json()["columns"]) == (3, 2)


def test_file_is_stored_under_random_id_not_client_name(client):
    body = post(client, "secret-name.csv", CSV).json()
    stored = list(get_settings().upload_dir.iterdir())
    assert [p.name for p in stored] == [f"{body['file_id']}.csv"]


def test_path_traversal_filename_is_neutralised(client):
    response = post(client, "../../evil.csv", CSV)
    assert response.status_code == 201
    assert response.json()["filename"] == "evil.csv"
    uploads = get_settings().upload_dir
    assert all(p.parent == uploads for p in uploads.iterdir())
    assert not (uploads.parent.parent / "evil.csv").exists()


@pytest.mark.parametrize("name", ["malware.exe", "notes.txt", "old.xls", "noextension"])
def test_unsupported_extension_rejected(client, name):
    response = post(client, name, CSV)
    assert response.status_code == 415
    assert error_code(response) == "unsupported_file_type"


def test_fake_xlsx_rejected(client):
    response = post(client, "fake.xlsx", b"just some text, not a workbook")
    assert response.status_code == 422
    assert error_code(response) == "invalid_file_content"


def test_corrupt_xlsx_with_zip_header_rejected(client):
    response = post(client, "broken.xlsx", b"PK\x03\x04 this is not really a zip")
    assert response.status_code == 422
    assert error_code(response) == "unreadable_file"


def test_csv_with_binary_content_rejected(client):
    response = post(client, "bin.csv", b"a,b\n1,\x00\x01\n")
    assert response.status_code == 422
    assert error_code(response) == "invalid_file_content"


def test_non_utf8_csv_rejected(client):
    response = post(client, "latin.csv", "a,b\n1,caf\xe9\n".encode("latin-1"))
    assert response.status_code == 422
    assert error_code(response) == "invalid_file_content"


def test_empty_file_rejected(client):
    response = post(client, "empty.csv", b"")
    assert response.status_code == 400
    assert error_code(response) == "empty_file"


def test_header_only_csv_rejected(client):
    response = post(client, "header.csv", b"a,b,c\n")
    assert response.status_code == 422
    assert error_code(response) == "empty_dataset"


def test_oversize_file_rejected(client, monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    get_settings.cache_clear()
    big = b"a,b\n" + b"1,2\n" * 400_000  # about 1.6 MB
    response = post(client, "big.csv", big)
    assert response.status_code == 413
    assert error_code(response) == "file_too_large"
    assert not any(get_settings().upload_dir.iterdir())  # nothing left on disk


def test_missing_file_field_is_validation_error(client):
    response = client.post("/upload")
    assert response.status_code == 422
    assert error_code(response) == "validation_error"


def test_rejected_upload_leaves_no_file_behind(client):
    post(client, "fake.xlsx", b"nope")
    assert not any(get_settings().upload_dir.iterdir())


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("../../etc/passwd.csv", "passwd.csv"),
        ("C:\\Users\\me\\data.csv", "data.csv"),
        ("ok.csv", "ok.csv"),
        ("", "upload"),
        (None, "upload"),
    ],
)
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected


def test_resolve_upload_returns_path_for_valid_id(client):
    file_id = post(client, "sales.csv", CSV).json()["file_id"]
    path = resolve_upload(file_id)
    assert path.is_file()
    assert path.parent == get_settings().upload_dir.resolve()


@pytest.mark.parametrize(
    "bad_id", ["../../etc/passwd", "short", "A" * 32, "g" * 32, "", "a" * 31 + "/"]
)
def test_resolve_upload_rejects_malformed_ids(bad_id):
    with pytest.raises(AppError) as info:
        resolve_upload(bad_id)
    assert info.value.status_code == 400


def test_resolve_upload_unknown_id_is_404():
    with pytest.raises(AppError) as info:
        resolve_upload("0" * 32)
    assert info.value.status_code == 404

from pathlib import Path

SAMPLE_CSV = Path(__file__).resolve().parent.parent / "sample_data" / "sales_raw.csv"


def upload_sample(client) -> str:
    """Upload the synthetic sales dataset through the real endpoint and return its file_id."""
    response = client.post(
        "/upload", files={"file": ("sales_raw.csv", SAMPLE_CSV.read_bytes(), "text/csv")}
    )
    assert response.status_code == 201
    return response.json()["file_id"]

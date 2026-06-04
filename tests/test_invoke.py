"""
Tests for the PDF Extraction Agent.

Run with:
    pytest tests/test_invoke.py -v
"""

import io
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


# ---------------------------------------------------------------------------
# Helper: minimal valid PDF bytes (hand-crafted minimal valid PDF)
# ---------------------------------------------------------------------------

MINIMAL_PDF = b"""%PDF-1.4
1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj
2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj
3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj
4 0 obj<</Length 44>>
stream
BT /F1 12 Tf 72 720 Td (Invoice INV-9999 Total: $500) Tj ET
endstream
endobj
5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj
xref
0 6
0000000000 65535 f
0000000009 00000 n
0000000058 00000 n
0000000115 00000 n
0000000266 00000 n
0000000360 00000 n
trailer<</Size 6/Root 1 0 R>>
startxref
441
%%EOF"""


def _pdf_upload(request_id: str = "req_test"):
    return client.post(
        "/invoke",
        data={"request_id": request_id},
        files={"file": ("sample.pdf", io.BytesIO(MINIMAL_PDF), "application/pdf")},
    )


# ---------------------------------------------------------------------------
# Health endpoint
# ---------------------------------------------------------------------------

def test_health_returns_200():
    response = client.get("/health")
    assert response.status_code == 200


def test_health_payload():
    data = client.get("/health").json()
    assert data["status"] == "ok"
    assert data["service"] == "pdf-extraction-agent"
    assert "uptime_seconds" in data
    assert isinstance(data["uptime_seconds"], (int, float))


# ---------------------------------------------------------------------------
# Manifest endpoint
# ---------------------------------------------------------------------------

def test_manifest_returns_200():
    response = client.get("/manifest")
    assert response.status_code == 200


def test_manifest_required_fields():
    data = client.get("/manifest").json()
    required = [
        "agent_name", "agent_id", "description", "protocol_type",
        "endpoint_url", "owner_domain", "capabilities",
        "input_formats", "output_formats", "tags",
    ]
    for field in required:
        assert field in data, f"Missing manifest field: {field}"


def test_manifest_capabilities():
    data = client.get("/manifest").json()
    caps = data["capabilities"]
    assert "pdf-text-extraction" in caps
    assert "field-extraction" in caps
    assert "document-structuring" in caps


# ---------------------------------------------------------------------------
# Invoke endpoint — happy path
# ---------------------------------------------------------------------------

def test_invoke_valid_pdf_returns_200():
    response = _pdf_upload()
    assert response.status_code == 200


def test_invoke_response_shape():
    data = _pdf_upload().json()
    assert data["status"] == "processed"
    assert data["is_valid"] is True
    assert "document_type" in data
    assert "page_count" in data
    assert "confidence_score" in data
    assert "extraction_warnings" in data
    assert "fields" in data
    assert "suggested_action" in data


def test_invoke_file_too_large():
    # Enforce a small max size via environment variable or just test the default limit (10MB)
    # We upload an 11MB file to trigger the limit
    large_file = io.BytesIO(b"\x00" * (11 * 1024 * 1024))
    response = client.post(
        "/invoke",
        data={"request_id": "req_large"},
        files={"file": ("large.pdf", large_file, "application/pdf")},
    )
    assert response.status_code == 413
    assert "File too large" in response.json()["detail"]


def test_invoke_confidence_score_range():
    data = _pdf_upload().json()
    score = data["confidence_score"]
    assert 0.0 <= score <= 1.0


def test_invoke_suggested_action_present():
    data = _pdf_upload().json()
    assert isinstance(data["suggested_action"], str)
    assert len(data["suggested_action"]) > 0


def test_invoke_extraction_warnings_is_list():
    data = _pdf_upload().json()
    assert isinstance(data["extraction_warnings"], list)


# ---------------------------------------------------------------------------
# Invoke endpoint — validation failures
# ---------------------------------------------------------------------------

def test_invoke_unsupported_file_type_returns_422():
    response = client.post(
        "/invoke",
        data={"request_id": "req_bad"},
        files={"file": ("document.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert response.status_code == 422


def test_invoke_missing_request_id_returns_422():
    response = client.post(
        "/invoke",
        files={"file": ("sample.pdf", io.BytesIO(MINIMAL_PDF), "application/pdf")},
    )
    assert response.status_code == 422


def test_invoke_missing_file_returns_422():
    response = client.post(
        "/invoke",
        data={"request_id": "req_nofile"},
    )
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Invoke endpoint — image upload
# ---------------------------------------------------------------------------

def test_invoke_png_accepted():
    # A 1x1 white PNG (minimal valid PNG bytes)
    minimal_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00"
        b"\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18"
        b"\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    response = client.post(
        "/invoke",
        data={"request_id": "req_png"},
        files={"file": ("photo.png", io.BytesIO(minimal_png), "image/png")},
    )
    # Should be accepted (200), even if text extraction returns warnings
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True

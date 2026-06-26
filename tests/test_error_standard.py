"""
pytest suite – validates the error standard contract.

Run:  pytest tests/ -v
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app, raise_server_exceptions=False)

REQUIRED_KEYS = {"request_id", "timestamp", "status", "error_code", "message"}


def assert_error_shape(data: dict, expected_status: int, expected_code: str):
    assert REQUIRED_KEYS.issubset(data.keys()), f"Missing keys in: {data}"
    assert data["status"] == expected_status
    assert data["error_code"] == expected_code
    assert data["request_id"].startswith("req_")
    assert isinstance(data["timestamp"], float)


# ── Happy path ────────────────────────────────────────────────────────────────
def test_health():
    r = client.get("/health")
    assert r.status_code == 200


def test_ok():
    r = client.get("/demo/ok")
    assert r.status_code == 200


# ── Domain errors ──────────────────────────────────────────────────────────────
def test_not_found():
    r = client.get("/demo/not-found")
    assert r.status_code == 404
    assert_error_shape(r.json(), 404, "NOT_FOUND")
    assert "99" in r.json()["message"]


def test_forbidden():
    r = client.get("/demo/forbidden")
    assert r.status_code == 403
    assert_error_shape(r.json(), 403, "FORBIDDEN")


def test_upstream():
    r = client.get("/demo/upstream")
    assert r.status_code == 502
    assert_error_shape(r.json(), 502, "UPSTREAM_UNAVAILABLE")


def test_domain_validation_with_details():
    r = client.get("/demo/domain-validation")
    assert r.status_code == 400
    body = r.json()
    assert_error_shape(body, 400, "VALIDATION_ERROR")
    assert len(body["details"]) == 2
    fields = [d["field"] for d in body["details"]]
    assert "destination.country_code" in fields


# ── FastAPI / Pydantic validation ─────────────────────────────────────────────
def test_pydantic_validation_bad_body():
    r = client.post("/demo/validate-body", json={"name": "Alice", "email": "not-an-email", "age": "old"})
    assert r.status_code == 422 or r.status_code == 400
    body = r.json()
    assert body["error_code"] in ("VALIDATION_ERROR", "UNPROCESSABLE_ENTITY")
    assert len(body["details"]) > 0


def test_pydantic_validation_missing_fields():
    r = client.post("/demo/validate-body", json={})
    assert r.status_code in (400, 422)
    body = r.json()
    assert len(body["details"]) >= 3  # name, email, age all missing


# ── Unhandled crash hides internals ───────────────────────────────────────────
def test_crash_hides_internals():
    r = client.get("/demo/crash")
    assert r.status_code == 500
    body = r.json()
    assert_error_shape(body, 500, "INTERNAL_ERROR")
    # Critical: stack trace MUST NOT leak
    assert "RuntimeError" not in str(body)
    assert "traceback" not in str(body).lower()
    assert "pool" not in str(body)


# ── Request ID is echoed in header ────────────────────────────────────────────
def test_request_id_in_header():
    r = client.get("/demo/not-found")
    assert "x-request-id" in r.headers
    header_id = r.headers["x-request-id"]
    body_id   = r.json()["request_id"]
    assert header_id == body_id


# ── Unknown route → 404 in standard shape ────────────────────────────────────
def test_unknown_route():
    r = client.get("/does/not/exist")
    assert r.status_code == 404
    assert_error_shape(r.json(), 404, "NOT_FOUND")

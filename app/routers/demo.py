"""
Demo endpoints – trigger every error type to see the standard in action.

GET  /demo/ok               → 200 success
GET  /demo/not-found        → 404 NOT_FOUND
GET  /demo/forbidden        → 403 FORBIDDEN
GET  /demo/validation       → 400 VALIDATION_ERROR (pydantic)
POST /demo/validate-body    → 422 on bad body
GET  /demo/crash            → 500 INTERNAL_ERROR (unhandled)
GET  /demo/upstream         → 502 UPSTREAM_UNAVAILABLE
"""

from fastapi import APIRouter
from pydantic import BaseModel, EmailStr

from app.exceptions import (
    NotFoundError, ForbiddenError, UpstreamError, ValidationError
)

router = APIRouter()


# ── Success ───────────────────────────────────────────────────────────────────
@router.get("/ok")
def ok():
    return {"message": "Everything is fine."}


# ── Domain errors ──────────────────────────────────────────────────────────────
@router.get("/not-found")
def not_found():
    raise NotFoundError("Widget with id=99 does not exist.")


@router.get("/forbidden")
def forbidden():
    raise ForbiddenError("You need the 'admin' role to access this resource.")


@router.get("/upstream")
def upstream():
    raise UpstreamError("Payment gateway timed out after 5 s.")


@router.get("/domain-validation")
def domain_validation():
    raise ValidationError(
        "Shipment destination is invalid.",
        details=[
            {"field": "destination.country_code", "issue": "Must be ISO 3166-1 alpha-2", "code": "invalid_format"},
            {"field": "destination.postal_code",  "issue": "Does not match country pattern", "code": "pattern_mismatch"},
        ]
    )


# ── Pydantic / FastAPI validation ─────────────────────────────────────────────
class UserPayload(BaseModel):
    name:  str
    email: EmailStr
    age:   int


@router.post("/validate-body")
def validate_body(payload: UserPayload):
    """POST with a bad body (e.g. missing fields or wrong types) to see VALIDATION_ERROR."""
    return {"received": payload.model_dump()}


# ── Unhandled crash ───────────────────────────────────────────────────────────
@router.get("/crash")
def crash():
    """Simulates a bug – client sees INTERNAL_ERROR, server logs the full trace."""
    raise RuntimeError("Database connection pool exhausted")  # never reaches client

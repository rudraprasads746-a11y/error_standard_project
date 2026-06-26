"""
Internal-to-Public Error Code Catalogue
────────────────────────────────────────
Rule: map every internal exception to ONE public error_code.
Stack traces and internal details NEVER reach the client.
"""

from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class ErrorDef:
    http_status: int
    error_code:  str
    message:     str
    docs_url:    str = "https://internal.docs/errors"

    @property
    def full_docs_url(self) -> str:
        return f"{self.docs_url}#{self.error_code}"


# ── Catalogue ─────────────────────────────────────────────────────────────────
ERRORS: dict[str, ErrorDef] = {

    # 400 – Bad Request
    "VALIDATION_ERROR": ErrorDef(
        400, "VALIDATION_ERROR",
        "One or more request fields failed validation."
    ),
    "MALFORMED_JSON": ErrorDef(
        400, "MALFORMED_JSON",
        "The request body could not be parsed as JSON."
    ),
    "MISSING_FIELD": ErrorDef(
        400, "MISSING_FIELD",
        "A required field is absent from the request."
    ),

    # 401 – Unauthenticated
    "UNAUTHENTICATED": ErrorDef(
        401, "UNAUTHENTICATED",
        "Authentication credentials are missing or invalid."
    ),

    # 403 – Forbidden
    "FORBIDDEN": ErrorDef(
        403, "FORBIDDEN",
        "You do not have permission to perform this action."
    ),

    # 404 – Not Found
    "NOT_FOUND": ErrorDef(
        404, "NOT_FOUND",
        "The requested resource does not exist."
    ),

    # 409 – Conflict
    "CONFLICT": ErrorDef(
        409, "CONFLICT",
        "The request conflicts with the current state of the resource."
    ),

    # 422 – Unprocessable Entity (FastAPI default for Pydantic)
    "UNPROCESSABLE_ENTITY": ErrorDef(
        422, "UNPROCESSABLE_ENTITY",
        "The request was well-formed but contained semantic errors."
    ),

    # 429 – Rate Limited
    "RATE_LIMITED": ErrorDef(
        429, "RATE_LIMITED",
        "Too many requests. Please slow down and retry after the indicated period."
    ),

    # 500 – Internal Server Error
    "INTERNAL_ERROR": ErrorDef(
        500, "INTERNAL_ERROR",
        "An unexpected error occurred. Our team has been notified."
    ),

    # 502 / 503 – Upstream issues
    "UPSTREAM_UNAVAILABLE": ErrorDef(
        502, "UPSTREAM_UNAVAILABLE",
        "A downstream service is unavailable. Please retry shortly."
    ),
    "SERVICE_UNAVAILABLE": ErrorDef(
        503, "SERVICE_UNAVAILABLE",
        "The service is temporarily unavailable. Please retry later."
    ),
}


def get(key: str) -> ErrorDef:
    """Return a known error definition or fall back to INTERNAL_ERROR."""
    return ERRORS.get(key, ERRORS["INTERNAL_ERROR"])

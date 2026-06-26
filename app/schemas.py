"""
Error Response Schema
─────────────────────
Every failed response MUST use ErrorResponse.
Never expose stack traces or internal details in the `details` field.
"""

from __future__ import annotations
from typing import Any, List, Optional
from pydantic import BaseModel, Field
import time


class ErrorDetail(BaseModel):
    """One granular problem inside a larger error (e.g. a validation field failure)."""
    field: Optional[str] = Field(None, description="Dot-path of the offending field, if applicable")
    issue: str          = Field(..., description="Human-readable description of this specific problem")
    code:  str          = Field(..., description="Machine-readable sub-code, e.g. 'value_too_short'")


class ErrorResponse(BaseModel):
    """
    Canonical error envelope returned by every endpoint on failure.

    JSON shape
    ----------
    {
      "request_id": "req_01J...",
      "timestamp":  1718000000.123,
      "status":     422,
      "error_code": "VALIDATION_ERROR",
      "message":    "One or more fields failed validation.",
      "docs_url":   "https://internal.docs/errors#VALIDATION_ERROR",
      "details": [
        { "field": "body.email", "issue": "Invalid e-mail format", "code": "invalid_format" }
      ]
    }
    """
    request_id: str            = Field(..., description="UUID injected by middleware – use for log lookup")
    timestamp:  float          = Field(default_factory=time.time, description="Unix epoch seconds (UTC)")
    status:     int            = Field(..., description="HTTP status code mirrored here for convenience")
    error_code: str            = Field(..., description="Stable machine-readable code from the error catalogue")
    message:    str            = Field(..., description="Short, user-safe explanation of what went wrong")
    docs_url:   Optional[str]  = Field(None, description="Link to error documentation")
    details:    List[ErrorDetail] = Field(default_factory=list, description="Per-field or per-item details")

    model_config = {"json_schema_extra": {
        "example": {
            "request_id": "req_01J3KX7PMXYZ",
            "timestamp": 1718000000.123,
            "status": 422,
            "error_code": "VALIDATION_ERROR",
            "message": "One or more fields failed validation.",
            "docs_url": "https://internal.docs/errors#VALIDATION_ERROR",
            "details": [
                {"field": "body.email", "issue": "Invalid e-mail format", "code": "invalid_format"}
            ]
        }
    }}

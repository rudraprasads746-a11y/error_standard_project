"""
FastAPI Exception Handlers
──────────────────────────
All unhandled exceptions converge here and are mapped to the
canonical ErrorResponse shape.  Stack traces stay server-side.
"""

from __future__ import annotations
import logging
import traceback

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import error_codes as ec
from app.exceptions import OrchestratorError
from app.request_id import RequestIDMiddleware, get_request_id
from app.schemas import ErrorDetail, ErrorResponse

logger = logging.getLogger("orchestrator.errors")


# ── Helper ────────────────────────────────────────────────────────────────────

def _build_response(
    request: Request,
    error_key: str,
    *,
    override_message: str | None = None,
    details: list[ErrorDetail] | None = None,
    override_status: int | None = None,
) -> JSONResponse:
    err_def = ec.get(error_key)
    http_status = override_status or err_def.http_status
    body = ErrorResponse(
        request_id=get_request_id(request),
        status=http_status,
        error_code=err_def.error_code,
        message=override_message or err_def.message,
        docs_url=err_def.full_docs_url,
        details=details or [],
    )
    return JSONResponse(status_code=http_status, content=body.model_dump())


# ── Handlers ──────────────────────────────────────────────────────────────────

async def orchestrator_error_handler(request: Request, exc: OrchestratorError) -> JSONResponse:
    """Handle domain-specific errors raised explicitly in route code."""
    logger.warning("Domain error [%s]: %s", exc.error_code, exc.message,
                   extra={"request_id": get_request_id(request)})
    details = [ErrorDetail(**d) for d in exc.details]
    return _build_response(request, exc.error_code, override_message=exc.message or None, details=details)


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Convert standard HTTP exceptions (e.g. HTTPException(404)) to ErrorResponse."""
    # Map status code to a known error code
    status_map = {
        400: "VALIDATION_ERROR",
        401: "UNAUTHENTICATED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "UNPROCESSABLE_ENTITY",
        429: "RATE_LIMITED",
        500: "INTERNAL_ERROR",
        502: "UPSTREAM_UNAVAILABLE",
        503: "SERVICE_UNAVAILABLE",
    }
    key = status_map.get(exc.status_code, "INTERNAL_ERROR")
    return _build_response(request, key, override_status=exc.status_code,
                           override_message=str(exc.detail) if exc.detail else None)


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Translate Pydantic/FastAPI validation errors into ErrorDetail items."""
    details = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err.get("loc", []))
        details.append(ErrorDetail(
            field=loc or None,
            issue=err.get("msg", "Invalid value"),
            code=err.get("type", "validation_error"),
        ))
    logger.info("Validation failed on %s %s – %d error(s)",
                request.method, request.url.path, len(details),
                extra={"request_id": get_request_id(request)})
    return _build_response(request, "VALIDATION_ERROR", details=details)


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Catch-all for unexpected exceptions.
    CRITICAL: log the full traceback server-side; send only INTERNAL_ERROR to client.
    """
    logger.error(
        "Unhandled exception on %s %s\n%s",
        request.method, request.url.path,
        traceback.format_exc(),
        extra={"request_id": get_request_id(request)},
    )
    return _build_response(request, "INTERNAL_ERROR")


# ── Registration ──────────────────────────────────────────────────────────────

def register_exception_handlers(app: FastAPI) -> None:
    """Call once in app factory to wire everything up."""
    app.add_middleware(RequestIDMiddleware)

    app.add_exception_handler(OrchestratorError, orchestrator_error_handler)          # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)         # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)   # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_exception_handler)                 # type: ignore[arg-type]

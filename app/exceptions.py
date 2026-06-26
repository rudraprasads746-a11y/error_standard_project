from typing import Any, Dict, List, Optional

class OrchestratorError(Exception):
    error_code: str = "INTERNAL_ERROR"
    details: List[Dict[str, Any]] = []

    def __init__(self, message: str = "", details=None):
        super().__init__(message)
        self.message = message
        self.details = details or []

class ValidationError(OrchestratorError):
    error_code = "VALIDATION_ERROR"

class NotFoundError(OrchestratorError):
    error_code = "NOT_FOUND"

class ConflictError(OrchestratorError):
    error_code = "CONFLICT"

class ForbiddenError(OrchestratorError):
    error_code = "FORBIDDEN"

class UnauthenticatedError(OrchestratorError):
    error_code = "UNAUTHENTICATED"

class UpstreamError(OrchestratorError):
    error_code = "UPSTREAM_UNAVAILABLE"

class RateLimitedError(OrchestratorError):
    error_code = "RATE_LIMITED" 

"""
Request ID Middleware
─────────────────────
Why request IDs matter
  1. TRACING    – correlate a single logical request across microservices,
                  queues, databases, and third-party APIs.
  2. SUPPORT    – a customer pastes one ID; your team finds every log line
                  without asking for reproduction steps.
  3. DEBUGGING  – search your log aggregator (Datadog, Loki, CloudWatch) by
                  request_id and see the full causal chain in seconds.
  4. AUDIT      – immutable proof of what happened when.

ID format: "req_" + a URL-safe UUID4, e.g. "req_550e8400-e29b-41d4-a716-446655440000"
IDs are injected by this middleware, never trusted from the client.
"""

import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


REQUEST_ID_CTX_KEY = "request_id"


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = f"req_{uuid.uuid4()}"
        request.state.request_id = request_id
        response = await call_next(request)
        # Echo back so the client can log/match it
        response.headers["X-Request-ID"] = request_id
        return response


def get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", f"req_{uuid.uuid4()}")

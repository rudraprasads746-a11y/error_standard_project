# Orchestrator – Error Response Standard (Assignment 11)

A fully runnable FastAPI project that implements the team-wide error response standard.

## Quick Start (3 commands)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the server
uvicorn app.main:app --reload

# 3. Open the interactive API docs
open http://localhost:8000/docs
```

## Run Tests

```bash
pytest tests/ -v
```

## Project Layout

```
error_standard_project/
├── app/
│   ├── main.py           ← FastAPI app factory
│   ├── schemas.py        ← ErrorResponse + ErrorDetail Pydantic models
│   ├── error_codes.py    ← Central catalogue: every error_code lives here
│   ├── exceptions.py     ← Domain exceptions (raise these in routes)
│   ├── error_handlers.py ← FastAPI exception handlers (wired once)
│   ├── request_id.py     ← Middleware that generates/echoes X-Request-ID
│   └── routers/
│       └── demo.py       ← Endpoints to trigger every error type
├── tests/
│   └── test_error_standard.py  ← Contract tests for the error shape
├── docs/
│   └── 11_error_standard.md    ← ★ One-page adoptable standard document
├── requirements.txt
└── README.md
```

## Try Every Error in the Browser

After `uvicorn app.main:app --reload`, visit http://localhost:8000/docs and call:

| Endpoint | Triggers |
|---|---|
| `GET /demo/ok` | 200 success |
| `GET /demo/not-found` | 404 NOT_FOUND |
| `GET /demo/forbidden` | 403 FORBIDDEN |
| `GET /demo/upstream` | 502 UPSTREAM_UNAVAILABLE |
| `GET /demo/domain-validation` | 400 VALIDATION_ERROR with details[] |
| `POST /demo/validate-body` | 422 Pydantic validation with per-field details |
| `GET /demo/crash` | 500 INTERNAL_ERROR (trace stays server-side) |

## Learning Syllabus

### Foundation (Week 1)
- **Python basics** — functions, classes, exceptions, type hints
- **HTTP fundamentals** — status codes (2xx/4xx/5xx), headers, request/response cycle
- **JSON** — structure, parsing, schema design

### Core Framework (Week 2)
- **FastAPI** — path operations, request body, query params, Pydantic models
  - Docs: https://fastapi.tiangolo.com/tutorial/
- **Pydantic v2** — BaseModel, validators, `model_dump()`
  - Docs: https://docs.pydantic.dev/latest/

### Error Handling Deep-Dive (Week 3)
- **Python exceptions** — `raise`, `try/except`, custom exception classes
- **FastAPI exception handlers** — `@app.exception_handler`, `add_exception_handler()`
- **Starlette middleware** — `BaseHTTPMiddleware`, request/response lifecycle
- **Logging** — `logging` stdlib, structured logging, `extra={}` for context

### Observability (Week 4)
- **Distributed tracing concepts** — trace ID, span ID, propagation headers
- **OpenTelemetry** (optional) — instrument FastAPI automatically
- **Log aggregation** — Datadog / Grafana Loki / CloudWatch log queries by request_id

### Testing (Week 5)
- **pytest** — fixtures, parametrize, assert patterns
- **FastAPI TestClient** — in-process HTTP testing without a running server
- **Contract testing** — validate response shape, not just status codes

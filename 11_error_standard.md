# 11 — API Error-Response Standard
**Intern 11 | Orchestrator API**

---

## 1. Objective

Every endpoint in the orchestrator must fail in a **predictable, consistent, safe** way.
This document defines the error response shape, the request-ID contract, the
exception-to-error-code mapping, the FastAPI wiring, and the one-page team standard
that every engineer should follow.

---

## 2. Canonical Error Response Shape

Every non-2xx response body **must** look exactly like this:

```json
{
  "request_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "error_code":  "VALIDATION_ERROR",
  "message":     "Request validation failed.",
  "details": [
    {
      "field": "body.email",
      "issue": "must be a valid email address",
      "value": "bad@@example"
    }
  ]
}
```

### Field reference

| Field        | Type            | Required | Description |
|--------------|-----------------|----------|-------------|
| `request_id` | `string (uuid)` | ✅        | Echo of the inbound `X-Request-ID` header (auto-generated if absent). Use this when filing a support ticket or searching logs. |
| `error_code` | `string (enum)` | ✅        | Machine-readable constant – never changes, safe to switch-on in client code. |
| `message`    | `string`        | ✅        | Short, human-readable summary. Safe to display in a UI toast. Never contains stack traces or internal paths. |
| `details`    | `array`         | ✅ (may be empty) | Zero or more field-level or item-level elaborations. |

### Detail item

| Sub-field | Type     | Required | Description |
|-----------|----------|----------|-------------|
| `field`   | `string` | ❌        | Dot-path of the offending field, e.g. `body.user.email` |
| `issue`   | `string` | ✅        | What is wrong with that field |
| `value`   | `any`    | ❌        | The bad value (omit when the field is sensitive, e.g. passwords) |

---

## 3. Why Request IDs Matter

### 3.1 Distributed tracing

Modern services are composed of many microservices. A single user action can fan out
across the orchestrator, a database, a payment gateway, and a notification service.
Without a shared correlation token you cannot connect log lines across those processes.

```
Browser ──► Orchestrator ──► UserService ──► Database
  X-Request-ID: abc-123          abc-123         abc-123
```

Every hop forwards the same `X-Request-ID`. Every log line includes it. A single grep
on `abc-123` reconstructs the complete call chain.

### 3.2 Customer support

When a user reports "my request failed", they can copy the `request_id` from the error
dialog. Support engineers paste it into Datadog / Splunk / CloudWatch and see the exact
error, the full context, and any internal details — without asking the user a dozen
follow-up questions.

### 3.3 Log correlation

```
INFO  [abc-123] POST /api/v1/users → 201 (45 ms)
ERROR [abc-123] DependencyError: psycopg2 connection refused at 10.0.0.1   ← internal only
```

The `request_id` ties the access log (HTTP layer) to the application log (business layer)
even when they land in different log sinks.

### 3.4 Implementation contract

| Where | What |
|-------|------|
| Inbound header | `X-Request-ID` (client-supplied UUID or auto-generated) |
| Outbound header | `X-Request-ID` always echoed in response |
| Error body | `request_id` field always present |
| Internal logs | Prefix every structured log line with `[<request_id>]` |

---

## 4. Public Error Codes

These are the only error codes the orchestrator ever sends. They are stable
identifiers — client code may switch/match on them.

| Code | HTTP | Meaning |
|------|------|---------|
| `VALIDATION_ERROR` | 422 | Request body / query / path parameter failed validation |
| `AUTHENTICATION_FAILED` | 401 | Missing or invalid credentials |
| `FORBIDDEN` | 403 | Authenticated but not authorised |
| `RESOURCE_NOT_FOUND` | 404 | Requested entity does not exist |
| `CONFLICT` | 409 | Violates a uniqueness or state constraint |
| `RATE_LIMIT_EXCEEDED` | 429 | Too many requests |
| `UNPROCESSABLE_ENTITY` | 422 | Syntactically valid but semantically rejected |
| `INTERNAL_ERROR` | 500 | Unexpected server fault |
| `SERVICE_UNAVAILABLE` | 503 | API is temporarily offline (maintenance, overload) |
| `UPSTREAM_TIMEOUT` | 504 | A dependency did not respond in time |
| `DEPENDENCY_FAILURE` | 502 | A downstream service returned an error |

---

## 5. Exception → Error Code Mapping

Internal exceptions **must never** reach the client. The exception hierarchy ensures
a clean, consistent mapping:

```
OrchestratorError (base)
│
├── ValidationError       → VALIDATION_ERROR    (422)
├── AuthenticationError   → AUTHENTICATION_FAILED (401)
├── ForbiddenError        → FORBIDDEN           (403)
├── NotFoundError         → RESOURCE_NOT_FOUND  (404)
├── ConflictError         → CONFLICT            (409)
├── RateLimitError        → RATE_LIMIT_EXCEEDED (429)
├── DependencyError       → DEPENDENCY_FAILURE  (502)
└── UpstreamTimeoutError  → UPSTREAM_TIMEOUT    (504)

FastAPI RequestValidationError → VALIDATION_ERROR (422)   [auto-mapped]
StarletteHTTPException         → (status-code table)      [auto-mapped]
Exception (catch-all)          → INTERNAL_ERROR   (500)   [auto-mapped, traceback logged only]
```

### Golden rule: internals stay internal

```python
# ❌ WRONG – leaks DB connection string to the client
raise HTTPException(500, detail=f"psycopg2 error: {e}")

# ✅ CORRECT – safe public message; detail stays in server logs only
raise DependencyError(
    service="postgresql",
    log_detail=f"psycopg2.OperationalError: {e}",   # logged server-side, never sent
)
```

The `log_detail` parameter is written to structured logs. The client receives only:
```json
{
  "error_code": "DEPENDENCY_FAILURE",
  "message": "A downstream dependency is currently unavailable. Try again shortly."
}
```

---

## 6. FastAPI Exception Handlers

All four handler categories are wired in `app/exceptions/handlers.py` and registered
via `register_exception_handlers(app)` at startup.

```python
# app/exceptions/handlers.py  (excerpt)

def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(OrchestratorError,       _handle_orchestrator_error)
    app.add_exception_handler(RequestValidationError,  _handle_request_validation_error)
    app.add_exception_handler(StarletteHTTPException,  _handle_http_exception)
    app.add_exception_handler(Exception,               _handle_unhandled_exception)
```

Handler priority (FastAPI evaluates most-specific first):

1. **`OrchestratorError`** — domain exceptions with known HTTP status and error code
2. **`RequestValidationError`** — Pydantic body/query/path validation failures
3. **`StarletteHTTPException`** — framework-level HTTP errors (missing route, etc.)
4. **`Exception`** — catch-all; logs full traceback, returns opaque 500

---

## 7. JSON Schema (OpenAPI)

```json
{
  "ErrorResponse": {
    "type": "object",
    "required": ["request_id", "error_code", "message", "details"],
    "properties": {
      "request_id": { "type": "string", "format": "uuid" },
      "error_code":  { "type": "string", "enum": ["VALIDATION_ERROR", "AUTHENTICATION_FAILED",
                        "FORBIDDEN", "RESOURCE_NOT_FOUND", "CONFLICT", "RATE_LIMIT_EXCEEDED",
                        "UNPROCESSABLE_ENTITY", "INTERNAL_ERROR", "SERVICE_UNAVAILABLE",
                        "UPSTREAM_TIMEOUT", "DEPENDENCY_FAILURE"] },
      "message":     { "type": "string" },
      "details": {
        "type": "array",
        "items": {
          "type": "object",
          "required": ["issue"],
          "properties": {
            "field": { "type": "string" },
            "issue": { "type": "string" },
            "value": {}
          }
        }
      }
    }
  }
}
```

---

## 8. Project Structure

```
error_standard_project/
├── app/
│   ├── main.py                     ← FastAPI app, request-ID middleware
│   ├── exceptions/
│   │   ├── __init__.py
│   │   ├── models.py               ← ErrorCode enum, ErrorResponse, all domain exceptions
│   │   └── handlers.py             ← register_exception_handlers()
│   └── routers/
│       ├── __init__.py
│       └── demo.py                 ← 8 demo endpoints covering every error type
├── tests/
│   └── test_error_standard.py      ← 15 pytest tests
├── docs/
│   └── ERROR_RESPONSE_STANDARD.md  ← one-page team adoption guide
├── requirements.txt
└── 11_error_standard.md            ← this document
```

---

## 9. Running the Project

### Prerequisites
- Python 3.11+

### Install and run

```bash
# 1. Clone / unzip the project
cd error_standard_project

# 2. Create a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Start the API
uvicorn app.main:app --reload

# 5. Open interactive docs
#    http://127.0.0.1:8000/docs
```

### Run the test suite

```bash
pytest tests/ -v
```

Expected output: **15 passed**.

### Try it with curl

```bash
# 404
curl -s http://localhost:8000/api/v1/users/99 | python -m json.tool

# 422 (Pydantic)
curl -s -X POST http://localhost:8000/api/v1/users \
  -H "Content-Type: application/json" \
  -d '{"email":"bad","username":"","age":"abc"}' | python -m json.tool

# 500 – no internals leaked
curl -s http://localhost:8000/api/v1/crash | python -m json.tool

# Custom request ID
curl -s http://localhost:8000/api/v1/users/99 \
  -H "X-Request-ID: my-custom-id-001" | python -m json.tool
```

---

## 10. Learning Syllabus

Work through these topics **in order**. Each builds on the previous one.

### Phase 1 – Python foundations (1 week)
| Topic | Resource |
|-------|----------|
| Python data classes and type hints | [Real Python – Type Checking](https://realpython.com/python-type-checking/) |
| `enum.Enum` and string enums | Python docs → `enum` module |
| Exception hierarchy and `raise` / `except` | [Real Python – Exceptions](https://realpython.com/python-exceptions/) |
| `logging` module (levels, formatters, structured logs) | Python docs → `logging` HOWTO |

### Phase 2 – Pydantic v2 (3 days)
| Topic | Resource |
|-------|----------|
| `BaseModel`, `Field`, validators | [Pydantic v2 docs](https://docs.pydantic.dev/latest/) |
| `model_dump()`, `model_json_schema()` | Pydantic serialisation guide |
| Custom validators and `model_config` | Pydantic validation guide |

### Phase 3 – FastAPI (1 week)
| Topic | Resource |
|-------|----------|
| Path / query / body parameters | [FastAPI Tutorial](https://fastapi.tiangolo.com/tutorial/) |
| `HTTPException` and `RequestValidationError` | FastAPI → Exception Handlers |
| `app.add_exception_handler()` | FastAPI → Custom Exception Handlers |
| Middleware (`@app.middleware("http")`) | FastAPI → Middleware |
| OpenAPI / Swagger UI auto-docs | FastAPI → First Steps |
| `APIRouter` and prefix grouping | FastAPI → Bigger Applications |

### Phase 4 – HTTP and API design (3 days)
| Topic | Resource |
|-------|----------|
| HTTP status codes (1xx–5xx) | [MDN HTTP Status Codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status) |
| REST API design principles | [Google API Design Guide](https://cloud.google.com/apis/design) |
| Problem Details for HTTP APIs | [RFC 7807](https://www.rfc-editor.org/rfc/rfc7807) |
| Request tracing & correlation IDs | AWS / GCP distributed tracing docs |

### Phase 5 – Testing (3 days)
| Topic | Resource |
|-------|----------|
| `pytest` basics (fixtures, parametrize) | [pytest docs](https://docs.pytest.org/) |
| FastAPI `TestClient` | FastAPI → Testing |
| Writing negative tests (error paths) | "Test the sad path" – Martin Fowler blog |

### Phase 6 – Security (2 days)
| Topic | Resource |
|-------|----------|
| OWASP API Security Top 10 | [owasp.org](https://owasp.org/www-project-api-security/) |
| Information exposure through error messages | OWASP A09 |
| Security logging best practices | OWASP Logging Cheat Sheet |

---

*Deliverable produced by Intern 11.*

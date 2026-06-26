# Error Response Standard — `11_error_standard.md`
**Version 1.0 · Orchestrator Team · June 2026**

---

## 1 · Purpose

Every endpoint in the orchestrator must fail **predictably**.  
This one-page document is the single source of truth for how we shape, generate, and consume error responses across the entire service.  Adopting it means any developer, support agent, or monitoring system can understand a failure without reading source code.

---

## 2 · Canonical Error JSON Shape

```jsonc
{
  "request_id": "req_550e8400-e29b-41d4-a716-446655440000",  // ① unique per request
  "timestamp":  1718000000.123,                               // ② UTC epoch seconds
  "status":     422,                                          // ③ mirrors HTTP status
  "error_code": "VALIDATION_ERROR",                           // ④ stable machine code
  "message":    "One or more fields failed validation.",      // ⑤ user-safe text
  "docs_url":   "https://internal.docs/errors#VALIDATION_ERROR", // ⑥ deep-link to runbook
  "details": [                                                // ⑦ optional per-item breakdown
    {
      "field": "body.email",
      "issue": "Invalid e-mail format",
      "code":  "invalid_format"
    }
  ]
}
```

### Field contract

| # | Field | Type | Required | Notes |
|---|-------|------|----------|-------|
| ① | `request_id` | string | **yes** | `"req_" + UUIDv4`, injected by middleware |
| ② | `timestamp` | float | **yes** | UTC epoch; never client-supplied |
| ③ | `status` | integer | **yes** | Mirrors the HTTP status code |
| ④ | `error_code` | string | **yes** | Must exist in the error catalogue |
| ⑤ | `message` | string | **yes** | Safe for end-users; no internals |
| ⑥ | `docs_url` | string | no | Link to runbook / error catalogue |
| ⑦ | `details` | array | no | Each item has `field?`, `issue`, `code` |

> **Rule:** `details` entries describe *specific* sub-problems (e.g., bad fields).  
> The top-level `message` must always stand alone without them.

---

## 3 · Why Request IDs Matter

```
Client  ──[POST /orders]──►  Orchestrator  ──►  Payment API
                                   │
                              logs with
                           request_id = "req_abc123"
                                   │
                              ◄── error ──
                         X-Request-ID: req_abc123
                         body.request_id: req_abc123
```

| Need | How `request_id` helps |
|------|------------------------|
| **Distributed tracing** | Attach to every downstream call; reconstruct the full call graph |
| **Customer support** | User pastes one ID → team finds every log line in seconds |
| **Log correlation** | Cross-reference app logs, DB slow-query logs, and API gateway logs |
| **Incident response** | Pinpoint the exact request that caused a spike without reproduction |

**Rules:**
- Generated server-side on every request — never accepted from clients.
- Echoed in both the JSON body (`request_id`) and the response header (`X-Request-ID`).
- Propagated to all downstream service calls as `X-Request-ID`.
- Logged at the start and end of every request, plus on every error.

---

## 4 · Error Code Catalogue

All codes live in `app/error_codes.py`.  Add new entries there — never invent ad-hoc strings in route handlers.

| `error_code` | HTTP | When to use |
|---|---|---|
| `VALIDATION_ERROR` | 400 | Field-level or semantic input errors |
| `MALFORMED_JSON` | 400 | Unparseable request body |
| `MISSING_FIELD` | 400 | Required field absent |
| `UNAUTHENTICATED` | 401 | Missing / expired credentials |
| `FORBIDDEN` | 403 | Authenticated but not authorised |
| `NOT_FOUND` | 404 | Resource does not exist |
| `CONFLICT` | 409 | State conflict (duplicate, version mismatch) |
| `UNPROCESSABLE_ENTITY` | 422 | Well-formed but semantically invalid (Pydantic default) |
| `RATE_LIMITED` | 429 | Client exceeded request quota |
| `INTERNAL_ERROR` | 500 | **Default catch-all** — never leak internals |
| `UPSTREAM_UNAVAILABLE` | 502 | Downstream service returned an error or timed out |
| `SERVICE_UNAVAILABLE` | 503 | Planned maintenance or capacity issue |

---

## 5 · Internal Exception → Public Error Code Mapping

```
Route handler raises…          →  Error handler maps to…     →  Client sees
─────────────────────────────────────────────────────────────────────────────
NotFoundError("Widget 99…")    →  NOT_FOUND (404)            →  safe message
ForbiddenError(…)              →  FORBIDDEN (403)            →  safe message
ValidationError(…, details=[]) →  VALIDATION_ERROR (400)     →  safe message + details
RequestValidationError (FastAPI)→  VALIDATION_ERROR (400/422) →  per-field details
HTTPException(status_code=N)   →  mapped by status code      →  safe message
RuntimeError / any Exception   →  INTERNAL_ERROR (500)       →  generic message only
                                                               ← stack trace STAYS IN LOG
```

> **Golden rule:** stack traces, SQL queries, internal service names, and file paths  
> **never** appear in `message` or `details`. They go to the server log only.

---

## 6 · FastAPI Implementation Quick-Reference

```python
# 1. Raise a domain error inside any route:
from app.exceptions import NotFoundError, ValidationError

def get_widget(widget_id: int):
    if not db.exists(widget_id):
        raise NotFoundError(f"Widget {widget_id} does not exist.")

# 2. With per-field details:
    raise ValidationError("Destination invalid.", details=[
        {"field": "country_code", "issue": "Must be ISO 3166-1 alpha-2", "code": "invalid_format"}
    ])

# 3. Everything else is automatic:
#    - RequestIDMiddleware injects request_id
#    - register_exception_handlers() catches all exceptions
#    - Pydantic errors → VALIDATION_ERROR with details[]
#    - Uncaught Exception → INTERNAL_ERROR (trace stays server-side)
```

Register once in your app factory:
```python
from app.error_handlers import register_exception_handlers
register_exception_handlers(app)   # adds middleware + all handlers
```

---

## 7 · Adoption Checklist

- [ ] Never `return JSONResponse({"error": "..."})` directly — always raise an `OrchestratorError` subclass  
- [ ] Never log a stack trace with `print()` — use `logger.error(..., exc_info=True)`  
- [ ] Never add an `error_code` not in `app/error_codes.py` without a PR updating the catalogue  
- [ ] Always propagate `X-Request-ID` to downstream HTTP calls  
- [ ] All new exception types must extend `OrchestratorError` and set `error_code`  
- [ ] Tests must assert `error_code`, `request_id` presence, and that internals are absent from 5xx bodies  

---

## 8 · JSON Schema (for API consumers / contract testing)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ErrorResponse",
  "type": "object",
  "required": ["request_id", "timestamp", "status", "error_code", "message"],
  "properties": {
    "request_id": { "type": "string", "pattern": "^req_" },
    "timestamp":  { "type": "number" },
    "status":     { "type": "integer", "minimum": 400, "maximum": 599 },
    "error_code": { "type": "string" },
    "message":    { "type": "string" },
    "docs_url":   { "type": "string", "format": "uri" },
    "details": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["issue", "code"],
        "properties": {
          "field": { "type": "string" },
          "issue": { "type": "string" },
          "code":  { "type": "string" }
        }
      }
    }
  },
  "additionalProperties": false
}
```

---

*Owner: Intern 11 · Review cycle: quarterly · Questions → #platform-eng Slack*

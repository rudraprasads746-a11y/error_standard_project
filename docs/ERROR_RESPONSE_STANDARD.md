# Error Response Standard — Team Reference Card
**Orchestrator API | v1.0 | Adopt immediately for all new endpoints**

---

## The Shape (copy this — never deviate)

```json
{
  "request_id": "<uuid>",
  "error_code":  "<SCREAMING_SNAKE_CASE>",
  "message":     "Human-readable, UI-safe summary.",
  "details":     []
}
```

`details` is always present (empty array `[]` when not applicable).

---

## Error Codes

| Code | HTTP | When to use |
|------|------|-------------|
| `VALIDATION_ERROR` | 422 | Bad field values in request |
| `AUTHENTICATION_FAILED` | 401 | No / invalid credentials |
| `FORBIDDEN` | 403 | Authenticated but not allowed |
| `RESOURCE_NOT_FOUND` | 404 | Entity missing |
| `CONFLICT` | 409 | Uniqueness / state violation |
| `RATE_LIMIT_EXCEEDED` | 429 | Throttled |
| `INTERNAL_ERROR` | 500 | Unexpected server fault |
| `DEPENDENCY_FAILURE` | 502 | Downstream service error |
| `UPSTREAM_TIMEOUT` | 504 | Downstream timed out |

---

## Raising Errors (copy-paste patterns)

```python
# Not found
raise NotFoundError("Order 7")

# Validation with field detail
raise ValidationError("Invalid field.", details=[
    ErrorDetail(field="body.quantity", issue="must be > 0", value=body.quantity)
])

# Downstream failure — NEVER expose the real error
raise DependencyError(
    service="redis",
    log_detail=f"ConnectionError: {e}",   # server-side log only
)

# Auth
raise AuthenticationError()
raise ForbiddenError("Requires admin role.")
```

**Never raise `HTTPException` directly. Never put exception messages or tracebacks in `message`.**

---

## Request ID Rules

1. **Read** `X-Request-ID` from inbound request (middleware handles this automatically).
2. **Echo** it in the response header `X-Request-ID` (middleware handles this automatically).
3. **Include** it in every log line: `logger.error("[%s] ...", request_id)`.
4. **Surface** it in the error body so clients can quote it in support tickets.

---

## What Must NEVER Appear in `message` or `details`

- Stack traces (`Traceback`, `File "..."`)
- Internal hostnames / IPs
- Database driver errors (`psycopg2`, `pymongo`, etc.)
- File system paths
- Secrets, tokens, passwords
- Internal service names or versions

When in doubt → use `INTERNAL_ERROR` with a generic message and log the real cause.

---

## Checklist Before Merging

- [ ] Error body matches the canonical shape
- [ ] `request_id` is present in body **and** response header
- [ ] `error_code` uses an approved enum value
- [ ] `message` is safe to display to end users
- [ ] Internal exception details written to logs, **not** to the response
- [ ] Handler registered in `register_exception_handlers()` (or domain exception subclasses `OrchestratorError`)
- [ ] Negative-path test added in `tests/`

---

*Questions? See `11_error_standard.md` for full rationale and examples.*

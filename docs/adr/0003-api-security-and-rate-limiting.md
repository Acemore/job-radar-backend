# 0003. API Security, Rate Limiting, and Health Probes

## Status

Accepted

## Context

Exposing the FastAPI application to the public internet introduces risks of interactive API schema discovery, endpoint scraping abuse, temporary file exhaustion during report exports, and false-positive liveness checks when PostgreSQL is degraded.

Main challenges:

* Protecting OpenAPI/Swagger documentation without breaking zero-config local development.
* Throttling heavy file-export endpoints separately from standard read endpoints behind a reverse proxy.
* Ensuring temporary CSV/XLSX artifacts do not leak on disk and `/health` reflects true database availability.

## Decision

* **Documentation Protection:** Disabled default unauthenticated docs routes and mounted `/docs`, `/redoc`, and `/openapi.json` behind `HTTPBasic` authentication using `secrets.compare_digest` when `DOCS_USERNAME` and `DOCS_PASSWORD` are configured (normalizing empty environment strings to `None`).
* **Sliding-Window Rate Limiting:** Implemented custom in-memory `RateLimitMiddleware` (`SlidingWindow`) keyed by client IP (`X-Forwarded-For` aware) and route bucket (`60 req/min` for `/api/*`, `5 req/min` for `/api/vacancies/export`), exempting `/health`.
* **Safe Exports & Deep Health Probe:** Switched report generation to `NamedTemporaryFile` with `BackgroundTasks` cleanup (`unlink(missing_ok=True)`) and updated `/health` to execute `SELECT 1`, returning `503 Service Unavailable` on database failure.

## Consequences

### Pros

* Zero external dependencies (no Redis required for single-node rate limiting).
* Immediate protection against export abuse, disk leaks, and silent database outages.

### Cons

* In-memory rate-limit buckets reset on container restart and do not share state across multiple API replicas.

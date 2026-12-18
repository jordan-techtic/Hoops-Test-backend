# API contract

HTTP JSON API for the Hoops backend. Paths are relative to `{API_BASE_URL}/api/` unless noted.

## Overview

### Base URL

| Variable | Default |
| --- | --- |
| `API_BASE_URL` | `http://127.0.0.1:8000` |

Example: `GET {API_BASE_URL}/api/health/`.

### Authentication

JWT (Simple JWT) with Bearer tokens.

1. **Obtain tokens** — `POST /api/auth/token/` with JSON `username` and `password`.
2. **Protected endpoints** — `Authorization: Bearer <access_token>`.
3. **Refresh** — `POST /api/auth/token/refresh/` with JSON `{ "refresh": "<refresh_token>" }`.

Token lifetimes: access 30 minutes, refresh 1 day. Default permission is authenticated; public views disable authentication explicitly.

### CORS

Single allowed origin from `FRONTEND_ORIGIN` (default `http://localhost:5173`). Credentials allowed.

### Common response shapes

**Structured errors:**

```json
{
  "detail": "<human-readable message>",
  "code": "<machine-readable code>"
}
```

**Unhandled server errors:** status `500`, body `{ "detail": "An unexpected error occurred.", "code": "server_error" }`.

**Unknown routes:** status `404`, body `{ "detail": "Not found.", "code": "not_found" }`.

---

## Endpoints

### `GET /api/health/`

Liveness and PostgreSQL connectivity. No authentication.

**Success — database available:** `200`, `{ "status": "healthy", "database": "ok" }`.

**Database unavailable:** `503`, `{ "status": "degraded", "database": "unavailable" }`.

### `POST /api/auth/token/`

Obtain JWT access and refresh tokens. No authentication.

**Body:** `{ "username": string, "password": string }`.

**Success:** `200`, `{ "access": string, "refresh": string }`.

**Invalid credentials:** `401`, structured error with `code` `authentication_failed`.

### `POST /api/auth/token/refresh/`

Issue a new access token. No authentication.

**Body:** `{ "refresh": string }`.

**Success:** `200`, `{ "access": string }`.

**Invalid or expired refresh token:** `401`, structured error.

### `GET /api/auth/status/`

Verify authentication. Requires Bearer access token.

**Success:** `200`, `{ "authenticated": true, "user_id": number, "username": string }`.

**Missing or invalid token:** `401`, structured error with `code` `not_authenticated`.
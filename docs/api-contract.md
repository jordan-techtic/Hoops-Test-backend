# API contract

HTTP JSON API implemented by the Django REST backend. Unless noted, paths are under `{API_BASE_URL}/api/`.

## Overview

### Base URL

| Variable | Typical value |
| --- | --- |
| `API_BASE_URL` | `http://127.0.0.1:8000` |

Example: `GET {API_BASE_URL}/api/health/`.

### Authentication

The API uses [Simple JWT](https://django-rest-framework-simplejwt.readthedocs.io/) bearer access tokens.

1. **Login (obtain tokens)** — `POST {API_BASE_URL}/api/auth/token/` with JSON body `username` and `password` (Django `User.username` and password). On success, response includes `access` and `refresh` string tokens.
2. **Authenticated requests** — send header `Authorization: Bearer <access_token>`. Accepted header type is `Bearer` only.
3. **Refresh access token** — `POST {API_BASE_URL}/api/auth/token/refresh/` with JSON `{ "refresh": "<refresh_token>" }`. Returns a new `access` token only (refresh rotation is disabled).
4. **Lifetimes** — access token: 30 minutes; refresh token: 1 day.

Default DRF permission is `IsAuthenticated`. Endpoints that are public set `permission_classes` to `AllowAny` and/or clear `authentication_classes`.

### CORS

- **Allowed origins:** a single origin, from environment variable `FRONTEND_ORIGIN` (default `http://localhost:5173`), exposed as `CORS_ALLOWED_ORIGINS`.
- **Credentials:** `CORS_ALLOW_CREDENTIALS` is `true` (browsers may send cookies on cross-origin requests when the frontend origin matches).

### Start the server

From the `backend/` directory with the virtual environment activated and PostgreSQL available:

```bash
python manage.py runserver
```

The dev server listens at `http://127.0.0.1:8000/` by default.

### Common error shape

Most error responses are JSON objects:

```json
{
  "detail": "<human-readable message>",
  "code": "<machine-readable code>"
}
```

Field validation errors (`400`) use `code` `invalid`. The `detail` string is a single flattened message built from field keys and serializer errors (see `api.exceptions.api_exception_handler`).

**Unhandled exceptions:** `500`, `{ "detail": "An unexpected error occurred.", "code": "server_error" }`.

**Unknown routes under `/api/`:** `404`, `{ "detail": "Not found.", "code": "not_found" }` (Django `handler404`).

Successful JSON responses use `Content-Type: application/json` unless stated otherwise.

---

## Endpoints

### `GET /api/health/`

Liveness and PostgreSQL connectivity check.

| | |
| --- | --- |
| **Auth** | None (`AllowAny`, authentication disabled) |

**Path / query parameters:** none.

**Request body:** none.

**Success — database reachable:** `200`

```json
{
  "status": "string — \"healthy\"",
  "database": "string — \"ok\""
}
```

**Database unreachable:** `503`

```json
{
  "status": "string — \"degraded\"",
  "database": "string — \"unavailable\""
}
```

---

### `POST /api/auth/token/`

Obtain JWT access and refresh tokens.

| | |
| --- | --- |
| **Auth** | None (public; uses Simple JWT `TokenObtainPairView`) |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `username` | string | yes |
| `password` | string | yes |

**Success:** `200`

```json
{
  "access": "string — JWT access token",
  "refresh": "string — JWT refresh token"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `401` | `{ "detail": "<credentials message>", "code": "authentication_failed" }` — invalid username/password or inactive user (Django auth) |

---

### `POST /api/auth/token/refresh/`

Issue a new access token from a valid refresh token.

| | |
| --- | --- |
| **Auth** | None (public; uses Simple JWT `TokenRefreshView`) |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `refresh` | string | yes |

**Success:** `200`

```json
{
  "access": "string — new JWT access token"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Structured error; invalid/expired refresh token uses `code` `token_not_valid` (Simple JWT) |

---

### `GET /api/auth/status/`

Confirms the request carries a valid access JWT and returns basic identity.

| | |
| --- | --- |
| **Auth** | Required — `Authorization: Bearer <access_token>` |

**Path / query parameters:** none.

**Request body:** none.

**Success:** `200`

```json
{
  "authenticated": true,
  "user_id": "integer — Django User.pk",
  "username": "string — User.get_username()"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `401` | `{ "detail": "<message>", "code": "not_authenticated" }` — missing `Authorization` header |
| `401` | Structured error with `code` `token_not_valid` or `authentication_failed` — malformed, invalid, or expired access token |

---

### `GET /api/me/profile/`

Return the authenticated user's profile.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Extra** | User must be active (`is_active`); inactive users are rejected before loading profile |

**Path / query parameters:** none.

**Request body:** none.

**Success:** `200`

```json
{
  "first_name": "string",
  "last_name": "string",
  "email": "string",
  "phone": "string",
  "role": "string",
  "bio": "string",
  "avatar_url": "string | null — absolute URL to private avatar endpoint, or null if no avatar",
  "organization_access": [
    { "name": "string — organization name" }
  ],
  "updated_at": "string | null — ISO 8601 UTC with Z suffix, or null if never updated"
}
```

Empty string fields are returned as `""` when unset. `avatar_url`, when set, points to `GET /api/media/private/avatars/<user_id>/` on the same host.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | `{ "detail": "<message>", "code": "not_authenticated" }` |
| `401` | Invalid/expired token (see auth status) |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Profile retrieval failed.", "code": "server_error" }` |

---

### `PATCH /api/me/profile/`

Partially update the authenticated user's profile. Updating `role` does not change `can_manage_users`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; user must be active |

**Path / query parameters:** none.

**Request body (JSON):** all fields optional; at least one recognized field may be sent. Unknown keys are rejected.

| Field | Type | Constraints |
| --- | --- | --- |
| `first_name` | string | max length 150, may be blank |
| `last_name` | string | max length 150, may be blank |
| `email` | string | valid email, max length 254, cannot be blank if present |
| `phone` | string | max length 50, may be blank |
| `role` | string | max length 100, may be blank |
| `bio` | string | may be blank |

**Success:** `200` — same profile object shape as `GET /api/me/profile/` (including refreshed `updated_at` when fields were saved).

If the body is valid but contains no recognized fields (e.g. `{}`), the server returns the current profile without persisting changes (`200`).

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — invalid JSON object, unknown fields, invalid/blank `email`, or other serializer errors |
| `401` | Not authenticated / bad token |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `409` | `{ "detail": "A user with that email already exists.", "code": "conflict" }` — email taken by another user |
| `500` | `{ "detail": "Profile save failed.", "code": "server_error" }` |
| `500` | `{ "detail": "Profile retrieval failed.", "code": "server_error" }` — failure after save or on empty patch read |

---

### `POST /api/me/password/`

Change the authenticated user's password and record `password_changed_at` on the profile.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; user must be active |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `current_password` | string | yes |
| `new_password` | string | yes — must be non-empty |
| `confirm_password` | string | yes — must match `new_password` |

**Success:** `200`

```json
{
  "detail": "Password changed."
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — wrong `current_password`, blank `new_password`, or `confirm_password` mismatch (flattened `detail` mentions the field) |
| `401` | Not authenticated / bad token |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Password save failed.", "code": "server_error" }` |

---

### `GET /api/me/password/last-updated/`

Return when the user last changed their password (profile metadata).

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; user must be active |

**Path / query parameters:** none.

**Request body:** none.

**Success:** `200`

```json
{
  "last_changed_at": "string | null — ISO 8601 UTC with Z suffix, or null if never changed"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Not authenticated / bad token |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Password metadata retrieval failed.", "code": "server_error" }` |

---

### `GET /api/media/private/avatars/{user_id}/`

Stream the avatar image for a user. URL is user-scoped; only the owner may read it.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; user must be authenticated **and** active (`IsActiveAuthenticated`) |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `user_id` | integer | Django `User.pk` of the avatar owner |

**Query parameters:** none.

**Request body:** none.

**Success:** `200` — binary image body; `Content-Type` is `image/*` (from `FileResponse`).

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Not authenticated / bad token |
| `403` | `{ "detail": "You do not have permission to perform this action.", "code": "permission_denied" }` — inactive user or failed permission check |
| `403` | `{ "detail": "You may only access your own avatar.", "code": "permission_denied" }` — authenticated active user requesting another user's `user_id` |
| `404` | `{ "detail": "Not found.", "code": "not_found" }` — no profile, or profile has no avatar file |

---

### `GET /api/manage-users/users/`

Paginated, filterable list of users for administration. Requires the `can_manage_users` flag on the caller's profile.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user with `profile.can_manage_users == true` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | string | no | Case-insensitive substring match on `first_name`, `last_name`, or `email` |
| `role` | string | no | Exact match on `profile.role` |
| `status` | string | no | `active` (`is_active=true`) or `inactive` (`is_active=false`) |
| `page` | string | no | Positive integer, default `1`; page size is fixed at 20 |

**Request body:** none.

**Success:** `200`

```json
{
  "results": [
    {
      "id": "integer — User.pk",
      "first_name": "string",
      "last_name": "string",
      "email": "string",
      "role": "string",
      "status": "string — \"active\" | \"inactive\"",
      "last_active_at": "string | null — ISO 8601 UTC with Z suffix"
    }
  ],
  "total": "integer — count after filters",
  "page": "integer — current page",
  "page_size": 20,
  "filter_options": {
    "roles": ["string — distinct non-empty profile roles, sorted"],
    "statuses": ["active", "inactive"]
  }
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — `detail` is one of: `Invalid status filter.`, `Invalid page.`, `Page out of range.` |
| `401` | Not authenticated / bad token |
| `403` | `{ "detail": "You do not have permission to manage users.", "code": "permission_denied" }` — missing `can_manage_users` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` — manager account inactive |
| `500` | `{ "detail": "User list retrieval failed.", "code": "server_error" }` |

---

### `POST /api/manage-users/invitations/`

Submit an invitation for a new team member email. Persists a `UserInvitation` and triggers the configured delivery backend (`LoggingInvitationDelivery` by default).

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as user list |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `email` | string | yes — valid email, max length 254, non-blank |

**Success:** `201`

```json
{
  "id": "integer — UserInvitation.pk",
  "email": "string",
  "access": "string — always \"team_member\" for created invitations",
  "status": "string — always \"submitted\" for created invitations"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — missing/blank/invalid `email`, or invalid JSON body |
| `401` | Not authenticated / bad token |
| `403` | Permission denied (same as user list) |
| `409` | `{ "detail": "A user with that email already exists.", "code": "conflict" }` — case-insensitive match on existing `User.email` |
| `500` | `{ "detail": "Invitation submission failed.", "code": "server_error" }` — delivery or unexpected failure; invitation row is rolled back |

---

### `PATCH /api/manage-users/users/{user_id}/status/`

Enable or disable a user account (`User.is_active`). Enforces safeguards when disabling managers.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as user list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `user_id` | integer | Target `User.pk` |

**Query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `status` | string | yes — `"active"` or `"inactive"` |

**Success:** `200`

```json
{
  "id": "integer — target User.pk",
  "status": "string — \"active\" | \"inactive\" — requested status"
}
```

If the account already has the requested status, the handler still returns `200` with the same shape (no-op).

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — invalid or missing `status` (e.g. not `active`/`inactive`) |
| `401` | Not authenticated / bad token |
| `403` | Permission denied (same as user list) |
| `404` | `{ "detail": "User not found.", "code": "not_found" }` |
| `409` | `code` `conflict` — `detail` is one of: `You cannot disable your own account.`; `Cannot disable the last active account with user-management permission.`; or default `Account status change is not allowed.` |
| `500` | `{ "detail": "Account status save failed.", "code": "server_error" }` |
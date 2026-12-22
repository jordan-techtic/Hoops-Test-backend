# API contract

HTTP JSON API implemented by this Django REST backend. Paths below are relative to `{API_BASE_URL}`.

## Overview

### Base URL

| Variable | Typical value |
| --- | --- |
| `API_BASE_URL` | `http://127.0.0.1:8000` |

Example: `GET {API_BASE_URL}/api/health/`.

### Authentication

The API uses Simple JWT bearer access tokens.

1. **Login** — `POST {API_BASE_URL}/api/auth/token/` with JSON `{ "username": "<string>", "password": "<string>" }` (Django `User.username` and password). Success returns `{ "access": "<string>", "refresh": "<string>" }`.
2. **Authenticated requests** — send header `Authorization: Bearer <access_token>`. Only the `Bearer` scheme is accepted (`AUTH_HEADER_TYPES`).
3. **Refresh** — `POST {API_BASE_URL}/api/auth/token/refresh/` with JSON `{ "refresh": "<refresh_token>" }`. Returns a new `access` token. Refresh-token rotation is disabled.
4. **Lifetimes** — access token 30 minutes; refresh token 1 day.
5. **Password change** — tokens include a hash of the password hash (`CHECK_REVOKE_TOKEN`). After `POST /api/me/password/`, previously issued access and refresh tokens are rejected with `401` and `code` `password_changed`. The password-change response includes a new `access` / `refresh` pair.
6. **Inactive accounts** — a JWT for `is_active=false` is rejected at authentication with `401`, `{ "detail": "User is inactive", "code": "user_inactive" }`. Login with an inactive account or wrong credentials returns `401` with `code` `no_active_account`.
7. **Last activity** — `profile.last_active_at` is updated on token obtain, token refresh, and authenticated API requests, at most once per 5 minutes per user.

Default DRF permission is `IsAuthenticated`. Public endpoints set `AllowAny` and/or clear `authentication_classes`.

Management list/create/edit endpoints (`/api/manage-users/*`, `/api/management/*`) also require an active user with `profile.can_manage_users == true`. Calendar endpoints require an active user whose `profile.role` is exactly `Marketing Team Member`.

### CORS

- **Allowed origins:** the single origin from `FRONTEND_ORIGIN` (default `http://localhost:5173`), stored as `CORS_ALLOWED_ORIGINS`.
- **Credentials:** `CORS_ALLOW_CREDENTIALS` is `true`.

### Start the server

From the `backend/` directory with the virtual environment activated and PostgreSQL configured:

```bash
python manage.py runserver
```

The development server listens at `http://127.0.0.1:8000/` by default.

### Common error shapes

Most errors are:

```json
{
  "detail": "<human-readable message>",
  "code": "<machine-readable code>"
}
```

`code` comes from the exception (examples: `not_authenticated`, `token_not_valid`, `user_inactive`, `password_changed`, `no_active_account`, `permission_denied`, `not_found`, `conflict`, `invalid`, `server_error`). Simple JWT structured errors use their inner `detail` and `code`.

Field validation that is raised as DRF `ValidationError` (`400`) uses `code` `invalid`. `detail` is a flattened string `"<field>: <message>"` (space-joined when several fields fail). A non-field `detail` key is returned without a field prefix.

**Management create/edit/status field errors** (categories, holidays, activity types) bypass that flattening and return:

```json
{
  "errors": {
    "<field>": ["<message>"]
  }
}
```

Holiday CSV import row failures return `{ "row_errors": [ { "row": <integer>, "field": "<string>", "message": "<string>" } ] }` with status `400`.

**Unhandled exceptions:** `500`, `{ "detail": "An unexpected error occurred.", "code": "server_error" }`. The traceback is logged on the server.

**Unknown `/api/` routes:** `404`, `{ "detail": "Not found.", "code": "not_found" }` (Django `handler404`).

Successful JSON responses use `Content-Type: application/json` unless stated otherwise. `204` responses have an empty body.

---

## Endpoints

### `GET /api/health/`

Liveness and PostgreSQL connectivity.

| | |
| --- | --- |
| **Auth** | None (`AllowAny`; authentication disabled) |

**Path / query parameters:** none.

**Request body:** none.

**Success:** `200`

```json
{ "status": "healthy", "database": "ok" }
```

**Errors:**

| Status | Body |
| --- | --- |
| `503` | `{ "status": "degraded", "database": "unavailable" }` — database connection failed |

---

### `POST /api/auth/token/`

Obtain a JWT access/refresh pair. Records last activity for the authenticated user.

| | |
| --- | --- |
| **Auth** | None (`AllowAny`) |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `username` | string | yes |
| `password` | string | yes |

**Success:** `200`

```json
{
  "access": "string",
  "refresh": "string"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "detail": "<field>: <message>", "code": "invalid" }` — missing/invalid fields |
| `401` | `{ "detail": "<message>", "code": "no_active_account" }` — unknown user, wrong password, or inactive account |

---

### `POST /api/auth/token/refresh/`

Issue a new access token from a refresh token. Records last activity. Does not rotate the refresh token.

| | |
| --- | --- |
| **Auth** | None (`AllowAny`) |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `refresh` | string | yes |

**Success:** `200`

```json
{ "access": "string" }
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "detail": "<field>: <message>", "code": "invalid" }` — missing `refresh` |
| `401` | `{ "detail": "<message>", "code": "token_not_valid" }` — malformed or expired refresh token |
| `401` | `{ "detail": "<message>", "code": "no_active_account" }` — user for the token no longer exists |
| `401` | `{ "detail": "The user's password has been changed.", "code": "password_changed" }` |

---

### `GET /api/auth/status/`

Confirms the request carries a valid JWT.

| | |
| --- | --- |
| **Auth** | Required — `Authorization: Bearer <access>` |

**Path / query parameters:** none.

**Request body:** none.

**Success:** `200`

```json
{
  "authenticated": true,
  "user_id": "integer",
  "username": "string"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `401` | `{ "detail": "<message>", "code": "not_authenticated" }` — missing token |
| `401` | `{ "detail": "<message>", "code": "token_not_valid" }` — invalid/expired access token |
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` |
| `401` | `{ "detail": "<message>", "code": "password_changed" }` |

---

### `GET /api/me/profile/`

Return the authenticated user's profile.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |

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
  "avatar_url": "string | null",
  "organization_access": [{ "name": "string" }],
  "updated_at": "string | null"
}
```

Unset strings are `""`. `role` is read-only on this API. `avatar_url` is an absolute URL to `GET /api/media/private/avatars/<user_id>/`, or `null`. `updated_at` is ISO 8601 UTC with `Z`, or `null` if never updated.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Not authenticated / invalid token / inactive user / password changed (same codes as `GET /api/auth/status/`) |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` — only if an inactive user is authenticated without JWT rejection |
| `500` | `{ "detail": "Profile retrieval failed.", "code": "server_error" }` |

---

### `PATCH /api/me/profile/`

Partial update of the authenticated user's profile. Only submitted columns are persisted (`first_name`, `last_name`, `email` on `User`; `phone`, `bio`, and `updated_at` on the profile). `role` cannot be changed here.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |

**Path / query parameters:** none.

**Request body (JSON):** all fields optional; unknown keys are rejected.

| Field | Type | Constraints |
| --- | --- | --- |
| `first_name` | string | max length 150; blank allowed |
| `last_name` | string | max length 150; blank allowed |
| `email` | string | valid email, max length 254; must not be blank if present; unique case-insensitively |
| `phone` | string | max length 50; blank allowed |
| `bio` | string | blank allowed |

**Success:** `200` — same object as `GET /api/me/profile/`.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "detail": "<field>: <message>", "code": "invalid" }` — unknown field, blank email, invalid email, or non-object body (`Invalid JSON object.`) |
| `401` | Same as `GET /api/me/profile/` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `409` | `{ "detail": "A user with that email already exists.", "code": "conflict" }` |
| `500` | `{ "detail": "Profile save failed.", "code": "server_error" }` or `{ "detail": "Profile retrieval failed.", "code": "server_error" }` |

---

### `POST /api/me/password/`

Change the authenticated user's password. Existing JWT tokens are revoked. Returns a new token pair.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `current_password` | string | yes |
| `new_password` | string | yes — Django password validators apply |
| `confirm_password` | string | yes — must match `new_password` |

**Success:** `200`

```json
{
  "detail": "Password changed.",
  "access": "string",
  "refresh": "string"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "detail": "<field>: <message>", "code": "invalid" }` — incorrect current password, blank new password, confirmation mismatch, or Django validator messages on `new_password` |
| `401` | Same as `GET /api/me/profile/` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Password save failed.", "code": "server_error" }` |

---

### `GET /api/me/password/last-updated/`

When the password was last changed.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |

**Path / query parameters:** none.

**Request body:** none.

**Success:** `200`

```json
{ "last_changed_at": "string | null" }
```

ISO 8601 UTC with `Z` when set; `null` if the password has never been changed through this API.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Same as `GET /api/me/profile/` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Password metadata retrieval failed.", "code": "server_error" }` |

---

### `GET /api/media/private/avatars/{user_id}/`

Stream the avatar image. Only the owner may read it.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; user must be active |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `user_id` | integer | Django `User.pk` of the avatar owner |

**Query parameters:** none.

**Request body:** none.

**Success:** `200` — raw image bytes. `Content-Type` is guessed from the file name (fallback `application/octet-stream`). `Cache-Control: private, no-cache`.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Same JWT failures as other authenticated routes |
| `403` | `{ "detail": "You may only access your own avatar.", "code": "permission_denied" }` — authenticated as a different user |
| `403` | `{ "detail": "You do not have permission to perform this action.", "code": "permission_denied" }` — inactive authenticated user (this view uses `IsActiveAuthenticated`) |
| `404` | `{ "detail": "Not found.", "code": "not_found" }` — no profile, no avatar set, or missing file on disk |

---

### `GET /api/manage-users/users/`

Paginated user list for Manage Users. Page size is 6.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user with `profile.can_manage_users == true` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | string | no | Each whitespace-separated term must match first name, last name, or email (case-insensitive). Must not contain NUL (`\x00`). |
| `role` | string | no | Exact match on `profile.role`. Must not contain NUL. |
| `status` | string | no | `active` or `inactive` |
| `page` | string | no | Positive integer without leading zeros, default `1` |

**Request body:** none.

**Success:** `200`

```json
{
  "results": [
    {
      "id": "integer",
      "first_name": "string",
      "last_name": "string",
      "email": "string",
      "role": "string",
      "status": "active | inactive",
      "last_active_at": "string | null"
    }
  ],
  "total": "integer",
  "page": "integer",
  "page_size": 6,
  "filter_options": {
    "roles": ["string"],
    "statuses": ["active", "inactive"]
  }
}
```

`last_active_at` is ISO 8601 UTC with `Z`, or `null`. `filter_options.roles` is the distinct non-empty profile roles in the database.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — `detail` is one of: `Invalid search.`; `Invalid role.`; `Invalid status filter.`; `Invalid page: must be a positive whole number (1, 2, 3, ...).`; `Page out of range.` |
| `401` | Not authenticated / invalid token / inactive user / password changed |
| `403` | `{ "detail": "You do not have permission to manage users.", "code": "permission_denied" }` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "User list retrieval failed.", "code": "server_error" }` |

---

### `POST /api/manage-users/invitations/`

Create a pending invitation and send the invitation email. Access is always `team_member`; status is always `submitted`. Accepting the invitation (sign-up) is out of scope.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the user list |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `email` | string | yes — valid email, max length 254, nonblank |

**Success:** `201`

```json
{
  "id": "integer",
  "email": "string",
  "access": "team_member",
  "status": "submitted"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "detail": "<field>: <message>", "code": "invalid" }` — missing/blank/invalid email or non-object body |
| `401` | Same as user list |
| `403` | Permission denied (same as user list) |
| `409` | `{ "detail": "A user with that email already exists.", "code": "conflict" }` |
| `409` | `{ "detail": "An invitation for that email is already pending.", "code": "conflict" }` |
| `500` | `{ "detail": "Invitation submission failed.", "code": "server_error" }` — including email delivery failure |

---

### `PATCH /api/manage-users/users/{user_id}/status/`

Enable or disable an account (`User.is_active`). Only `is_active` is written.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the user list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `user_id` | integer | Target user primary key |

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `status` | string | yes — `active` or `inactive` |

**Success:** `200`

```json
{
  "id": "integer",
  "status": "active | inactive"
}
```

No-op when the user already has the requested status (`200` with the same shape).

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "detail": "status: <message>", "code": "invalid" }` — missing or not `active`/`inactive` |
| `401` | Same as user list |
| `403` | Permission denied (same as user list) |
| `404` | `{ "detail": "User not found.", "code": "not_found" }` |
| `409` | `{ "detail": "You cannot disable your own account.", "code": "conflict" }` |
| `409` | `{ "detail": "Cannot disable the last active account with user-management permission.", "code": "conflict" }` |
| `500` | `{ "detail": "Account status save failed.", "code": "server_error" }` |

---

### `GET /api/management/categories`

Paginated category list. Page size is 6. Search is a case-insensitive partial match on `name`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user with `profile.can_manage_users == true` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | string | no | Partial name match. Must not contain NUL (`\x00`). |
| `page` | string | no | Positive integer without leading zeros, default `1` |
| `active_only` | string | no | `true` or `false`; omitted means no status filter |

**Request body:** none.

**Success:** `200`

```json
{
  "results": [
    {
      "id": "integer",
      "name": "string",
      "description": "string",
      "status": "boolean",
      "created_date": "string"
    }
  ],
  "page": "integer",
  "page_size": 6,
  "total": "integer"
}
```

`created_date` is ISO 8601 UTC with `Z`. `description` is `""` when empty.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — `detail` is one of: `Invalid search.`; `Invalid filter.`; `Invalid page: must be a positive whole number (1, 2, 3, ...).`; `Page out of range.` |
| `401` | Not authenticated / invalid token / inactive user / password changed |
| `403` | `{ "detail": "You do not have permission to manage categories.", "code": "permission_denied" }` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Category list retrieval failed.", "code": "server_error" }` — no `results` payload |

---

### `POST /api/management/categories`

Create a category. New records start with `status: true`. Duplicate names are allowed.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the category list |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `name` | string | yes — nonblank; trimmed |
| `description` | string \| null | no — omitted or `null` stored as `""` |

Unknown keys are rejected.

**Success:** `201` — same object shape as a list row.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "<field>": ["<message>"] } }` — missing/blank `name`, unknown fields |
| `400` | `code` `invalid` — non-object JSON (`detail`: `Invalid JSON object.`) |
| `401` | Same as category list |
| `403` | Permission denied (same as category list) |
| `500` | `{ "detail": "Category save failed.", "code": "server_error" }` |

---

### `PATCH /api/management/categories/{id}`

Partial update. Only submitted fields are persisted. `created_date` is immutable.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the category list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Category primary key |

**Request body (JSON):** all fields optional; unknown keys are rejected.

| Field | Type | Constraints |
| --- | --- | --- |
| `name` | string | nonblank if present |
| `description` | string \| null | `null` stored as `""` |
| `status` | boolean | |

**Success:** `200` — same object shape as a list row.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "<field>": ["<message>"] } }` |
| `400` | `code` `invalid` — non-object JSON |
| `401` | Same as category list |
| `403` | Permission denied (same as category list) |
| `404` | `{ "detail": "Category not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Category save failed.", "code": "server_error" }` |

---

### `PATCH /api/management/categories/{id}/status`

Set the category active/inactive flag. Does not change name, description, or `created_date`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the category list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Category primary key |

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `status` | boolean | yes |

**Success:** `200`

```json
{
  "id": "integer",
  "status": "boolean"
}
```

No-op when the category already has the requested status.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "status": ["<message>"] } }` — missing or invalid `status` |
| `401` | Same as category list |
| `403` | Permission denied (same as category list) |
| `404` | `{ "detail": "Category not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Category save failed.", "code": "server_error" }` |

---

### `DELETE /api/management/categories/{id}`

Delete an unreferenced category. A category referenced by an activity type cannot be deleted.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the category list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Category primary key |

**Request body:** none.

**Success:** `204` — empty body.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Same as category list |
| `403` | Permission denied (same as category list) |
| `404` | `{ "detail": "Category not found.", "code": "not_found" }` |
| `409` | `{ "detail": "This category is referenced by an activity type and cannot be deleted.", "code": "conflict" }` |
| `500` | `{ "detail": "Category deletion failed.", "code": "server_error" }` |

---

### `GET /api/management/holidays`

Paginated holiday list. Page size is 6. Search is a case-insensitive partial match on `name`. Holidays are dated, non-recurring records.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user with `profile.can_manage_users == true` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | string | no | Partial name match. Must not contain NUL (`\x00`). |
| `page` | string | no | Positive integer without leading zeros, default `1` |

**Request body:** none.

**Success:** `200`

```json
{
  "results": [
    {
      "id": "integer",
      "name": "string",
      "start_date": "string — YYYY-MM-DD",
      "end_date": "string — YYYY-MM-DD",
      "status": "boolean"
    }
  ],
  "page": "integer",
  "page_size": 6,
  "total": "integer"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — `detail` is one of: `Invalid search.`; `Invalid page: must be a positive whole number (1, 2, 3, ...).`; `Page out of range.` |
| `401` | Not authenticated / invalid token / inactive user / password changed |
| `403` | `{ "detail": "You do not have permission to manage holidays.", "code": "permission_denied" }` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Holiday list retrieval failed.", "code": "server_error" }` |

---

### `POST /api/management/holidays`

Create a holiday. New records start with `status: true`. Duplicate names are allowed. `end_date` must not be before `start_date`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the holiday list |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `name` | string | yes — nonblank; trimmed |
| `start_date` | string | yes — ISO date `YYYY-MM-DD` |
| `end_date` | string | yes — ISO date `YYYY-MM-DD` |

Unknown keys are rejected.

**Success:** `201` — same object shape as a list row.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "<field>": ["<message>"] } }` — missing/blank `name`, invalid dates, `end_date` before `start_date` (`End date must not be before start date.`), unknown fields |
| `400` | `code` `invalid` — non-object JSON |
| `401` | Same as holiday list |
| `403` | Permission denied (same as holiday list) |
| `500` | `{ "detail": "Holiday save failed.", "code": "server_error" }` |

---

### `PATCH /api/management/holidays/{id}`

Partial update. Only submitted fields are persisted. Combined `start_date` / `end_date` must still have end on or after start.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the holiday list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Holiday primary key |

**Request body (JSON):** all fields optional; unknown keys are rejected.

| Field | Type | Constraints |
| --- | --- | --- |
| `name` | string | nonblank if present |
| `start_date` | string | ISO date `YYYY-MM-DD` |
| `end_date` | string | ISO date `YYYY-MM-DD` |
| `status` | boolean | |

**Success:** `200` — same object shape as a list row.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "<field>": ["<message>"] } }` |
| `400` | `code` `invalid` — non-object JSON |
| `401` | Same as holiday list |
| `403` | Permission denied (same as holiday list) |
| `404` | `{ "detail": "Holiday not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Holiday save failed.", "code": "server_error" }` |

---

### `PATCH /api/management/holidays/{id}/status`

Set the holiday active/inactive flag.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the holiday list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Holiday primary key |

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `status` | boolean | yes |

**Success:** `200`

```json
{
  "id": "integer",
  "status": "boolean"
}
```

No-op when the holiday already has the requested status.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "status": ["<message>"] } }` |
| `401` | Same as holiday list |
| `403` | Permission denied (same as holiday list) |
| `404` | `{ "detail": "Holiday not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Holiday save failed.", "code": "server_error" }` |

---

### `DELETE /api/management/holidays/{id}`

Delete a holiday.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the holiday list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Holiday primary key |

**Request body:** none.

**Success:** `204` — empty body.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Same as holiday list |
| `403` | Permission denied (same as holiday list) |
| `404` | `{ "detail": "Holiday not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Holiday deletion failed.", "code": "server_error" }` |

---

### `POST /api/management/holidays/import`

Atomically import holidays from a CSV file. The whole file is rejected if any row fails. Duplicate detection uses trimmed name (case-insensitive) plus `start_date` and `end_date` (status is ignored for that comparison). Empty rows are skipped.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the holiday list |
| **Content-Type** | `multipart/form-data` |

**Path / query parameters:** none.

**Request body (multipart):**

| Field | Type | Required |
| --- | --- | --- |
| `file` | file | yes — filename ending `.csv`, or `Content-Type` `text/csv` / `application/csv`; UTF-8 (BOM allowed) |

CSV columns (header row, case-insensitive): `name`, `start_date`, `end_date`, `status`. Data rows start at row `2`. `status` must be `true` or `false`. Dates are ISO `YYYY-MM-DD`. `end_date` must not be before `start_date`.

**Success:** `201`

```json
{ "imported_count": "integer" }
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "detail": "A CSV file is required.", "code": "invalid" }` |
| `400` | `{ "detail": "Unsupported file. Upload a CSV file.", "code": "invalid" }` |
| `400` | `{ "row_errors": [ { "row": "integer", "field": "string", "message": "string" } ] }` — header, encoding, empty file, malformed CSV, field validation, or duplicates |
| `401` | Same as holiday list |
| `403` | Permission denied (same as holiday list) |
| `500` | `{ "detail": "Holiday import failed.", "code": "server_error" }` |

Typical `row_errors` messages include: `CSV must include columns name, start_date, end_date, status.`; `File is not valid UTF-8 CSV.`; `CSV file is empty.`; `CSV file is malformed.`; `This field may not be blank.`; `Enter a valid ISO date (YYYY-MM-DD).`; `Status must be true or false.`; `End date must not be before start date.`; `Duplicate holiday with the same name and dates.`

---

### `GET /api/management/activity-types`

Paginated activity type list. Page size is 6. Search is a case-insensitive partial match on `name`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user with `profile.can_manage_users == true` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | string | no | Partial name match. Must not contain NUL (`\x00`). |
| `page` | string | no | Positive integer without leading zeros, default `1` |

**Request body:** none.

**Success:** `200`

```json
{
  "results": [
    {
      "id": "integer",
      "name": "string",
      "icon": "string | null",
      "description": "string | null",
      "category": "null | { \"id\": \"integer\", \"name\": \"string\" }",
      "color": "string | null",
      "status": "boolean",
      "created_date": "string"
    }
  ],
  "page": "integer",
  "page_size": 6,
  "total": "integer"
}
```

`created_date` is ISO 8601 UTC with `Z`. `color` is stored as `#RRGGBB` when set.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — `detail` is one of: `Invalid search.`; `Invalid page: must be a positive whole number (1, 2, 3, ...).`; `Page out of range.` |
| `401` | Not authenticated / invalid token / inactive user / password changed |
| `403` | `{ "detail": "You do not have permission to manage activity types.", "code": "permission_denied" }` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Activity type list retrieval failed.", "code": "server_error" }` — no `results` payload |

---

### `POST /api/management/activity-types`

Create an activity type from the panel fields in one request. New records start with `status: true` and a server-generated `created_date`. Duplicate names are allowed. Omitted optional fields are stored as `null`. All accepted fields are validated and persisted together; a validation failure creates no record.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the activity type list |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `name` | string | yes — nonblank; trimmed |
| `icon` | string \| null | no — omitted, blank, or `null` stored as `null` |
| `description` | string \| null | no — omitted, blank, or `null` stored as `null` |
| `category_id` | integer \| null | no — existing **active** category if supplied |
| `color` | string \| null | no — six hex digits with or without `#`; stored as `#RRGGBB`; blank/`null` stored as `null` |

Unknown keys (including `status`) are rejected.

**Success:** `201` — same object shape as a list row (`status` is always `true`).

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "<field>": ["<message>"] } }` — missing/blank `name`; `Enter a valid six-digit hexadecimal color code.`; `Invalid category.`; `Only active categories can be selected.`; unknown fields |
| `400` | `code` `invalid` — non-object JSON |
| `401` | Same as activity type list |
| `403` | Permission denied (same as activity type list) |
| `500` | `{ "detail": "Activity type save failed.", "code": "server_error" }` |

---

### `PATCH /api/management/activity-types/{id}`

Partial update. Only submitted fields are persisted. `created_date` is immutable. Nullable optional fields (`icon`, `description`, `category_id`, `color`) can be cleared with `null`. A newly selected category must be active; an already stored inactive category reference may be kept by omitting `category_id` or sending the same id.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the activity type list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Activity type primary key |

**Request body (JSON):** all fields optional; unknown keys are rejected.

| Field | Type | Constraints |
| --- | --- | --- |
| `name` | string | nonblank if present |
| `icon` | string \| null | |
| `description` | string \| null | |
| `category_id` | integer \| null | existing category; newly selected categories must be active |
| `color` | string \| null | six-digit hex, with or without `#`; stored as `#RRGGBB` |
| `status` | boolean | |

**Success:** `200` — same object shape as a list row.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "<field>": ["<message>"] } }` — field validation, invalid/inactive category, malformed color |
| `400` | `code` `invalid` — non-object JSON |
| `401` | Same as activity type list |
| `403` | Permission denied (same as activity type list) |
| `404` | `{ "detail": "Activity type not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Activity type save failed.", "code": "server_error" }` |

---

### `PATCH /api/management/activity-types/{id}/status`

Set the activity type active/inactive flag. Does not change name, icon, description, category, color, `created_date`, or existing references.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the activity type list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Activity type primary key |

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `status` | boolean | yes |

**Success:** `200`

```json
{
  "id": "integer",
  "status": "boolean"
}
```

No-op when the activity type already has the requested status.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "status": ["<message>"] } }` |
| `401` | Same as activity type list |
| `403` | Permission denied (same as activity type list) |
| `404` | `{ "detail": "Activity type not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Activity type save failed.", "code": "server_error" }` |

---

### `DELETE /api/management/activity-types/{id}`

Delete an unreferenced activity type. An activity type referenced by a scheduled calendar activity (`catalog_activity_type`) cannot be deleted.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the activity type list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Activity type primary key |

**Request body:** none.

**Success:** `204` — empty body.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Same as activity type list |
| `403` | Permission denied (same as activity type list) |
| `404` | `{ "detail": "Activity type not found.", "code": "not_found" }` |
| `409` | `{ "detail": "This activity type is referenced by a scheduled activity and cannot be deleted.", "code": "conflict" }` |
| `500` | `{ "detail": "Activity type deletion failed.", "code": "server_error" }` |

---

### `GET /api/calendar/activities/`

List **scheduled** activities whose date range overlaps an inclusive `[start, end]` window. Draft and cancelled activities are omitted.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user with `profile.role` exactly `Marketing Team Member` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `start` | string | yes | ISO date `YYYY-MM-DD` |
| `end` | string | yes | ISO date `YYYY-MM-DD`; must not be before `start`; inclusive span at most 366 days |
| `activity_type` | string | no | Only `content` is accepted as a filter |

**Request body:** none.

**Success:** `200`

```json
{
  "count": "integer",
  "results": [
    {
      "id": "string — UUID",
      "title": "string",
      "start_date": "string — YYYY-MM-DD",
      "end_date": "string | null — YYYY-MM-DD",
      "campaign_code": "string",
      "activity_type": "content | promotion | focus"
    }
  ]
}
```

`end_date` is `null` when the activity has no stored end (treated as a single-day event for overlap).

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — `detail` is one of: `start is required.`; `end is required.`; `Invalid start.`; `Invalid end.`; `start must not be after end.`; `Date range must not exceed 366 inclusive days.`; `Unsupported activity_type.` |
| `401` | Not authenticated / invalid token / inactive user / password changed |
| `403` | `{ "detail": "You do not have permission to access calendar data.", "code": "permission_denied" }` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Activity list retrieval failed.", "code": "server_error" }` |

---

### `GET /api/calendar/activities/{activity_id}/`

Overlay details and metrics for one **scheduled** activity.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the activity list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `activity_id` | UUID | Activity primary key |

**Query parameters:** none.

**Request body:** none.

**Success:** `200`

```json
{
  "id": "string — UUID",
  "title": "string",
  "start_date": "string — YYYY-MM-DD",
  "end_date": "string | null",
  "campaign_code": "string",
  "activity_type": "content | promotion | focus",
  "detail": {
    "event": "string | null",
    "event_cover_url": "string | null",
    "description": "string | null",
    "ab_testing": "string | null",
    "disabled": "boolean | null",
    "active_subscribers": "integer | null",
    "estimated_recipients": "integer | null",
    "estimated_revenue": "null | { \"amount\": \"string\", \"currency\": \"string\" }",
    "conversion_metric": "null | { \"value\": \"string\", \"unit\": \"percent\" }"
  }
}
```

`estimated_revenue` is `null` unless both amount and currency are set. `conversion_metric` is `null` when `conversion_value` is unset. Decimal amounts are formatted without scientific notation.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Same as activity list |
| `403` | Permission denied (same as activity list) |
| `404` | `{ "detail": "Scheduled activity not found.", "code": "not_found" }` — missing id, or not scheduled |
| `500` | `{ "detail": "Activity detail retrieval failed.", "code": "server_error" }` |

---

### `GET /api/calendar/annotations/`

Observances and background calendar overlays whose dates overlap an inclusive range.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the activity list |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `start_date` | string | yes | ISO date `YYYY-MM-DD` |
| `end_date` | string | yes | ISO date `YYYY-MM-DD`; must not be before `start_date` |

**Request body:** none.

**Success:** `200`

```json
{
  "observances": [
    {
      "id": "string — UUID",
      "name": "string",
      "date": "string — YYYY-MM-DD"
    }
  ],
  "overlays": [
    {
      "id": "string — UUID",
      "label": "string",
      "color": "string — #RRGGBB",
      "start_date": "string — YYYY-MM-DD",
      "end_date": "string — YYYY-MM-DD"
    }
  ]
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — `detail` is one of: `start_date is required.`; `end_date is required.`; `Invalid start_date.`; `Invalid end_date.`; `start_date must not be after end_date.` |
| `401` | Same as activity list |
| `403` | Permission denied (same as activity list) |
| `500` | `{ "detail": "Calendar annotations retrieval failed.", "code": "server_error" }` |

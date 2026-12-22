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
5. **Revocation on password change** — tokens carry a hash of the user's password hash (`CHECK_REVOKE_TOKEN`). After `POST /api/me/password/`, every access and refresh token issued before the change is rejected with `401` and `code` `password_changed`. The password-change response includes a new `access`/`refresh` pair; the client should store it to stay signed in.
6. **Inactive accounts** — a valid JWT for a user with `is_active=false` is rejected during authentication with `401`, `{ "detail": "User is inactive", "code": "user_inactive" }`. Login with an inactive account returns `401` with `code` `no_active_account`.
7. **Last activity** — `profile.last_active_at` (shown in the manage-users list) is updated on token obtain, token refresh, and authenticated API requests, at most once per 5 minutes per user.

Default DRF permission is `IsAuthenticated`. Public endpoints set `permission_classes` to `AllowAny` and/or clear `authentication_classes`.

### CORS

- **Allowed origins:** a single origin from environment variable `FRONTEND_ORIGIN` (default `http://localhost:5173`), exposed as `CORS_ALLOWED_ORIGINS`.
- **Credentials:** `CORS_ALLOW_CREDENTIALS` is `true`.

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

`code` is taken from the exception (e.g. `not_authenticated`, `token_not_valid`, `user_inactive`, `password_changed`, `no_active_account`, `permission_denied`, `not_found`, `conflict`, `invalid`, `server_error`). Simple JWT structured errors use their inner `detail` and `code` when present.

Field validation errors (`400`) use `code` `invalid`. The `detail` string is a single flattened message of the form `"<field>: <message>"`, joined with spaces when several fields fail (e.g. `"current_password: Incorrect password."`). Non-field messages are returned without a prefix when the serializer supplies only a top-level message. See `api.exceptions.api_exception_handler`.

**Unhandled exceptions:** `500`, `{ "detail": "An unexpected error occurred.", "code": "server_error" }`. The exception is logged with its traceback on the server.

**Unknown routes:** `404`, `{ "detail": "Not found.", "code": "not_found" }` (Django `handler404`).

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
| **Auth** | None (Simple JWT `TokenObtainPairView`) |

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
| `401` | `{ "detail": "No active account found with the given credentials", "code": "no_active_account" }` — invalid username/password or inactive user |

---

### `POST /api/auth/token/refresh/`

Issue a new access token from a valid refresh token.

| | |
| --- | --- |
| **Auth** | None (Simple JWT `TokenRefreshView`) |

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
| `401` | `code` `token_not_valid` — malformed, invalid, or expired refresh token |
| `401` | `{ "detail": "The user's password has been changed.", "code": "password_changed" }` — refresh token issued before the last password change |
| `401` | `code` `no_active_account` — the token's user no longer exists or is inactive |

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
| `401` | `code` `token_not_valid` — malformed, invalid, or expired access token |
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` |
| `401` | `{ "detail": "The user's password has been changed.", "code": "password_changed" }` |
| `401` | `code` `user_not_found` — user in token no longer exists |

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
  "avatar_url": "string | null — absolute URL to GET /api/media/private/avatars/<user_id>/, or null",
  "organization_access": [
    { "name": "string — organization name" }
  ],
  "updated_at": "string | null — ISO 8601 UTC with Z suffix, or null if never updated"
}
```

Unset string fields are `""`. `role` is read-only via this API (assign roles in Django admin or management commands).

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Not authenticated / invalid token / inactive user / password changed |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` — only if an inactive user is authenticated without JWT rejection |
| `500` | `{ "detail": "Profile retrieval failed.", "code": "server_error" }` |

---

### `PATCH /api/me/profile/`

Partially update the authenticated user's profile. The profile `role` cannot be changed through this endpoint. Only submitted columns are persisted (`first_name`/`last_name`/`email` on the user; `phone`/`bio` and `updated_at` on the profile).

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |

**Path / query parameters:** none.

**Request body (JSON):** all fields optional; unknown keys are rejected.

| Field | Type | Constraints |
| --- | --- | --- |
| `first_name` | string | max length 150, may be blank |
| `last_name` | string | max length 150, may be blank |
| `email` | string | valid email, max length 254, cannot be blank if present; unique among users (case-insensitive) |
| `phone` | string | max length 50, may be blank |
| `bio` | string | may be blank |

**Success:** `200` — same profile object shape as `GET /api/me/profile/`.

If the body is valid but contains no recognized fields (e.g. `{}`), the server returns the current profile without persisting changes (`200`).

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — invalid JSON object, unknown fields (e.g. `role`), invalid/blank `email`, or other serializer errors |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `409` | `{ "detail": "A user with that email already exists.", "code": "conflict" }` |
| `500` | `{ "detail": "Profile save failed.", "code": "server_error" }` |
| `500` | `{ "detail": "Profile retrieval failed.", "code": "server_error" }` — failure after save or on empty patch read |

---

### `POST /api/me/password/`

Change the authenticated user's password. Runs Django's configured password validators on `new_password`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `current_password` | string | yes |
| `new_password` | string | yes — non-empty; must pass `AUTH_PASSWORD_VALIDATORS` |
| `confirm_password` | string | yes — must match `new_password` |

**Success:** `200`

```json
{
  "detail": "Password changed.",
  "access": "string — new JWT access token",
  "refresh": "string — new JWT refresh token"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — wrong `current_password`, blank `new_password`, `confirm_password` mismatch, or password validator failures on `new_password` |
| `401` | Not authenticated / invalid token |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Password save failed.", "code": "server_error" }` |

---

### `GET /api/me/password/last-updated/`

Return when the user last changed their password.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |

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
| `401` | Not authenticated / invalid token / inactive user |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Password metadata retrieval failed.", "code": "server_error" }` |

---

### `GET /api/media/private/avatars/{user_id}/`

Stream the avatar image for a user. Only the owner may read it.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; user must be active (`IsActiveAuthenticated`) |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `user_id` | integer | Django `User.pk` of the avatar owner |

**Query parameters:** none.

**Request body:** none.

**Success:** `200` — binary image body; `Content-Type` from the file name (e.g. `image/png`, `image/jpeg`; `application/octet-stream` if unknown). `Cache-Control: private, no-cache`.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | `{ "detail": "You may only access your own avatar.", "code": "permission_denied" }` |
| `404` | `{ "detail": "Not found.", "code": "not_found" }` — no profile, no avatar set, or missing file on disk |

---

### `GET /api/manage-users/users/`

Paginated, filterable list of users. Requires `profile.can_manage_users`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user with `profile.can_manage_users == true` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | string | no | Whitespace-separated terms; each term must match (case-insensitive substring) `first_name`, `last_name`, or `email`. Must not contain NUL (`\x00`). |
| `role` | string | no | Exact match on `profile.role`. Must not contain NUL (`\x00`). |
| `status` | string | no | `active` (`is_active=true`) or `inactive` (`is_active=false`) |
| `page` | string | no | Positive integer without leading zeros, default `1`; page size is 6 |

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
  "page_size": 6,
  "filter_options": {
    "roles": ["string — distinct non-empty profile roles, sorted"],
    "statuses": ["active", "inactive"]
  }
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — `detail` is one of: `Invalid status filter.`; `Invalid search.`; `Invalid role.`; `Invalid page: must be a positive whole number (1, 2, 3, ...).`; `Page out of range.` |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | `{ "detail": "You do not have permission to manage users.", "code": "permission_denied" }` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "User list retrieval failed.", "code": "server_error" }` |

---

### `POST /api/manage-users/invitations/`

Submit an invitation for a new team member email. Persists a `UserInvitation` and sends email via Django's configured backend.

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
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as user list) |
| `409` | `{ "detail": "A user with that email already exists.", "code": "conflict" }` |
| `409` | `{ "detail": "An invitation for that email is already pending.", "code": "conflict" }` |
| `500` | `{ "detail": "Invitation submission failed.", "code": "server_error" }` — e.g. email delivery failure (invitation row rolled back) |

---

### `PATCH /api/manage-users/users/{user_id}/status/`

Enable or disable a user account (`User.is_active`).

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as user list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `user_id` | integer | Target `User.pk` |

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

No-op when the account already has the requested status (`200` with same shape).

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — invalid or missing `status` |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as user list) |
| `404` | `{ "detail": "User not found.", "code": "not_found" }` |
| `409` | `code` `conflict` — `detail` is one of: `You cannot disable your own account.`; `Cannot disable the last active account with user-management permission.`; or default `Account status change is not allowed.` |
| `500` | `{ "detail": "Account status save failed.", "code": "server_error" }` |

---

### `GET /api/management/categories`

Paginated category list for the manage-category table and the activity-type category selector. Requires the same management permission as user management (`profile.can_manage_users`). Page size is 6. `active_only=true` filters to active categories **before** pagination; consumers must request further pages to load every active choice.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user with `profile.can_manage_users == true` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | string | no | Case-insensitive partial match on category `name`. Must not contain NUL (`\x00`). |
| `page` | string | no | Positive integer without leading zeros, default `1`; page size is 6 |
| `active_only` | string | no | `true` (active only) or `false` (inactive only). Omitted: no status filter |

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
      "created_date": "string — ISO 8601 UTC with Z suffix"
    }
  ],
  "page": "integer — current page",
  "page_size": 6,
  "total": "integer — count after filters"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — `detail` is one of: `Invalid search.`; `Invalid filter.`; `Invalid page: must be a positive whole number (1, 2, 3, ...).`; `Page out of range.` |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | `{ "detail": "You do not have permission to manage categories.", "code": "permission_denied" }` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Category list retrieval failed.", "code": "server_error" }` — no `results` payload |

---

### `POST /api/management/categories`

Create a category. New records start active with a server-generated `created_date`. Duplicate names are allowed. Name must be nonblank after trimming.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the category list |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `name` | string | yes — nonblank |
| `description` | string | no — omitted or null becomes `""` |

**Success:** `201`

```json
{
  "id": "integer",
  "name": "string",
  "description": "string",
  "status": true,
  "created_date": "string — ISO 8601 UTC with Z suffix"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "<field>": ["<message>"] } }` — field validation (blank/missing `name`, unknown fields) |
| `400` | `code` `invalid` — invalid JSON object (`detail`) |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as category list) |
| `500` | `{ "detail": "Category save failed.", "code": "server_error" }` |

---

### `PATCH /api/management/categories/{id}`

Partially update the selected category. Only submitted fields are persisted. `created_date` is immutable. Duplicate names are allowed. A supplied name must be nonblank after trimming.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the category list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Target category primary key |

**Request body (JSON):** all fields optional; unknown keys are rejected.

| Field | Type | Constraints |
| --- | --- | --- |
| `name` | string | nonblank if present |
| `description` | string | may be blank |
| `status` | boolean | |

**Success:** `200` — same object shape as a list row.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "<field>": ["<message>"] } }` — field validation |
| `400` | `code` `invalid` — invalid JSON object (`detail`) |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as category list) |
| `404` | `{ "detail": "Category not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Category save failed.", "code": "server_error" }` |

---

### `PATCH /api/management/categories/{id}/status`

Set the category active/inactive flag. Does not change name, description, `created_date`, or existing references (e.g. activity types).

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the category list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Target category primary key |

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `status` | boolean | yes |

**Success:** `200`

```json
{
  "id": "integer",
  "status": "boolean — stored status"
}
```

No-op when the category already has the requested status (`200` with same shape).

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "status": ["<message>"] } }` — missing or invalid `status` |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as category list) |
| `404` | `{ "detail": "Category not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Category save failed.", "code": "server_error" }` |

---

### `DELETE /api/management/categories/{id}`

Delete an unreferenced category. A category referenced by an activity type cannot be deleted; disable it instead.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the category list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Target category primary key |

**Request body:** none.

**Success:** `204` — empty body.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as category list) |
| `404` | `{ "detail": "Category not found.", "code": "not_found" }` |
| `409` | `{ "detail": "This category is referenced by an activity type and cannot be deleted.", "code": "conflict" }` |
| `500` | `{ "detail": "Category deletion failed.", "code": "server_error" }` |

---

### `GET /api/management/activity-types`

Paginated activity type list for Manage Activity Type and the Create Activity Type background table. Requires `profile.can_manage_users`. Page size is 6.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user with `profile.can_manage_users == true` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | string | no | Case-insensitive partial match on activity type `name`. Must not contain NUL (`\x00`). |
| `page` | string | no | Positive integer without leading zeros, default `1`; page size is 6 |

**Request body:** none.

**Success:** `200`

```json
{
  "results": [
    {
      "id": "integer",
      "name": "string — stored Title / Activity Name",
      "icon": "string | null",
      "description": "string | null",
      "category": "null | { \"id\": \"integer\", \"name\": \"string\" }",
      "color": "string | null — #RRGGBB",
      "status": "boolean",
      "created_date": "string — ISO 8601 UTC with Z suffix"
    }
  ],
  "page": "integer — current page",
  "page_size": 6,
  "total": "integer — count after filters"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — `detail` is one of: `Invalid search.`; `Invalid page: must be a positive whole number (1, 2, 3, ...).`; `Page out of range.` |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | `{ "detail": "You do not have permission to manage activity types.", "code": "permission_denied" }` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Activity type list retrieval failed.", "code": "server_error" }` — no `results` payload |

---

### `POST /api/management/activity-types`

Create an activity type from the panel inputs in one request. New records start active with a server-generated `created_date`. Duplicate names are allowed. Omitted optional fields are stored as `null`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the activity type list |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `name` | string | yes — panel Title, nonblank |
| `icon` | string | no — omitted or blank becomes `null` |
| `description` | string \| null | no — omitted or blank becomes `null` |
| `category_id` | integer \| null | no — existing **active** category if supplied |
| `color` | string \| null | no — six-digit hex, with or without `#`; stored as `#RRGGBB` |

**Success:** `201`

```json
{
  "id": "integer",
  "name": "string",
  "icon": "string | null",
  "description": "string | null",
  "category": "null | { \"id\": \"integer\", \"name\": \"string\" }",
  "color": "string | null — #RRGGBB",
  "status": true,
  "created_date": "string — ISO 8601 UTC with Z suffix"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "<field>": ["<message>"] } }` — blank/missing `name`, invalid/inactive category, malformed color, unknown fields (`status`, …) |
| `400` | `code` `invalid` — invalid JSON object (`detail`) |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as activity type list) |
| `500` | `{ "detail": "Activity type save failed.", "code": "server_error" }` |

---

### `PATCH /api/management/activity-types/{id}`

Partially update the selected activity type. Only submitted fields are persisted. `created_date` is immutable. Nullable optional fields (`icon`, `description`, `category_id`, `color`) can be cleared with `null`. A newly selected category must be active; an already stored inactive category reference may be kept.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the activity type list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Target activity type primary key |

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
| `400` | `code` `invalid` — invalid JSON object (`detail`) |
| `401` | Not authenticated / invalid token / inactive user |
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
| `id` | integer | Target activity type primary key |

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `status` | boolean | yes |

**Success:** `200`

```json
{
  "id": "integer",
  "status": "boolean — stored status"
}
```

No-op when the activity type already has the requested status (`200` with same shape).

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "status": ["<message>"] } }` — missing or invalid `status` |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as activity type list) |
| `404` | `{ "detail": "Activity type not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Activity type save failed.", "code": "server_error" }` |

---

### `DELETE /api/management/activity-types/{id}`

Delete an unreferenced activity type. An activity type referenced by a scheduled calendar activity cannot be deleted; disable it instead.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the activity type list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Target activity type primary key |

**Request body:** none.

**Success:** `204` — empty body.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as activity type list) |
| `404` | `{ "detail": "Activity type not found.", "code": "not_found" }` |
| `409` | `{ "detail": "This activity type is referenced by a scheduled activity and cannot be deleted.", "code": "conflict" }` |
| `500` | `{ "detail": "Activity type deletion failed.", "code": "server_error" }` |

---

### `GET /api/management/holidays`

Paginated holiday list for Holiday Management. Requires the same management permission as user management (`profile.can_manage_users`). Page size is 6. Holidays are dated, non-recurring records.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user with `profile.can_manage_users == true` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `search` | string | no | Case-insensitive partial match on holiday `name`. Must not contain NUL (`\x00`). |
| `page` | string | no | Positive integer without leading zeros, default `1`; page size is 6 |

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
  "page": "integer — current page",
  "page_size": 6,
  "total": "integer — count after filters"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — `detail` is one of: `Invalid search.`; `Invalid page: must be a positive whole number (1, 2, 3, ...).`; `Page out of range.` |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | `{ "detail": "You do not have permission to manage holidays.", "code": "permission_denied" }` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Holiday list retrieval failed.", "code": "server_error" }` — no `results` payload |

---

### `POST /api/management/holidays`

Create a dated holiday. New records start active. Duplicate names are allowed. `end_date` must not precede `start_date`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the holiday list |

**Path / query parameters:** none.

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `name` | string | yes — nonblank |
| `start_date` | string | yes — ISO date `YYYY-MM-DD` |
| `end_date` | string | yes — ISO date `YYYY-MM-DD`, on or after `start_date` |

**Success:** `201`

```json
{
  "id": "integer",
  "name": "string",
  "start_date": "string — YYYY-MM-DD",
  "end_date": "string — YYYY-MM-DD",
  "status": true
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "<field>": ["<message>"] } }` — field validation (blank/missing `name`, invalid dates, end before start, unknown fields) |
| `400` | `code` `invalid` — invalid JSON object (`detail`) |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as holiday list) |
| `500` | `{ "detail": "Holiday save failed.", "code": "server_error" }` |

---

### `PATCH /api/management/holidays/{id}`

Partially update the selected holiday. Only submitted fields are persisted. The resulting record is validated (`end_date` must not precede `start_date`).

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the holiday list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Target holiday primary key |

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
| `400` | `{ "errors": { "<field>": ["<message>"] } }` — field validation |
| `400` | `code` `invalid` — invalid JSON object (`detail`) |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as holiday list) |
| `404` | `{ "detail": "Holiday not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Holiday save failed.", "code": "server_error" }` |

---

### `PATCH /api/management/holidays/{id}/status`

Set the holiday active/inactive flag. Does not change name or dates.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the holiday list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Target holiday primary key |

**Request body (JSON):**

| Field | Type | Required |
| --- | --- | --- |
| `status` | boolean | yes |

**Success:** `200`

```json
{
  "id": "integer",
  "status": "boolean — stored status"
}
```

No-op when the holiday already has the requested status (`200` with same shape).

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "errors": { "status": ["<message>"] } }` — missing or invalid `status` |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as holiday list) |
| `404` | `{ "detail": "Holiday not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Holiday save failed.", "code": "server_error" }` |

---

### `DELETE /api/management/holidays/{id}`

Delete the selected holiday.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the holiday list |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `id` | integer | Target holiday primary key |

**Request body:** none.

**Success:** `204` — empty body.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as holiday list) |
| `404` | `{ "detail": "Holiday not found.", "code": "not_found" }` |
| `500` | `{ "detail": "Holiday deletion failed.", "code": "server_error" }` |

---

### `POST /api/management/holidays/import`

Atomically import holidays from a CSV file. All rows are validated before any write. If any row is invalid or a duplicate, nothing is imported. An exact duplicate is the same trimmed case-insensitive name, start date and end date, regardless of status, either already stored or repeated in the file. A shared name alone is not a duplicate. Imported rows keep the status supplied in the CSV (`true` or `false`). Concurrent imports are serialised with a PostgreSQL advisory lock.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; same permission as the holiday list |

**Request:** `multipart/form-data` with file field `file`. Supported uploads are `.csv` files (or `text/csv` / `application/csv`). Headers: `name,start_date,end_date,status`. Dates are ISO `YYYY-MM-DD`.

**Success:** `201`

```json
{
  "imported_count": "integer"
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `{ "row_errors": [ { "row": "integer — 1-based file row", "field": "string", "message": "string" } ] }` — invalid or duplicate rows, or a malformed CSV |
| `400` | `code` `invalid` — missing file or unsupported upload (`detail`) |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Permission denied (same as holiday list) |
| `500` | `{ "detail": "Holiday import failed.", "code": "server_error" }` |

---

### `GET /api/calendar/activities/`

List scheduled activities whose inclusive date range overlaps the requested range. Only `status` `scheduled` is included. Missing `end_date` is treated as the start date for overlap. Results ordered by `start_date` then `id`; no pagination. `count` equals `results.length` after any filter.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user whose `profile.role` is exactly `Marketing Team Member` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `start` | string | yes | Range start, ISO date `YYYY-MM-DD` |
| `end` | string | yes | Range end, ISO date `YYYY-MM-DD`, inclusive |
| `activity_type` | string | no | When set, only `content` is supported |

Inclusive span `start` through `end` must not exceed 366 days. `start` must not be after `end`.

**Request body:** none.

**Success:** `200`

```json
{
  "count": "integer",
  "results": [
    {
      "id": "string — activity UUID",
      "title": "string",
      "start_date": "string — YYYY-MM-DD",
      "end_date": "string | null — YYYY-MM-DD",
      "campaign_code": "string",
      "activity_type": "string — \"content\" | \"promotion\" | \"focus\""
    }
  ]
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — missing/malformed `start`/`end`; `start must not be after end.`; `Date range must not exceed 366 inclusive days.`; `Unsupported activity_type.` |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | `{ "detail": "You do not have permission to access calendar data.", "code": "permission_denied" }` |
| `403` | `{ "detail": "Inactive account.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Activity list retrieval failed.", "code": "server_error" }` |

---

### `GET /api/calendar/activities/{activity_id}/`

Return overlay fields and metrics for one scheduled activity. Values come only from that activity's row; missing data is `null`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user whose `profile.role` is exactly `Marketing Team Member` |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `activity_id` | UUID string | Activity primary key |

**Request body:** none.

**Success:** `200`

```json
{
  "id": "string — activity UUID",
  "title": "string",
  "start_date": "string — YYYY-MM-DD",
  "end_date": "string | null — YYYY-MM-DD",
  "campaign_code": "string",
  "activity_type": "string",
  "detail": {
    "event": "string | null",
    "event_cover_url": "string | null",
    "description": "string | null",
    "ab_testing": "string | null",
    "disabled": "boolean | null",
    "active_subscribers": "integer | null",
    "estimated_recipients": "integer | null",
    "estimated_revenue": "null | { \"amount\": \"decimal string\", \"currency\": \"ISO-4217 string\" }",
    "conversion_metric": "null | { \"value\": \"decimal string\", \"unit\": \"percent\" }"
  }
}
```

`estimated_revenue` is `null` when amount or currency is missing. `conversion_metric.value` is a percentage, not a 0–1 fraction.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Calendar permission denied (see activities list) |
| `404` | `{ "detail": "Scheduled activity not found.", "code": "not_found" }` — unknown id or not `scheduled` |
| `500` | `{ "detail": "Activity detail retrieval failed.", "code": "server_error" }` |

---

### `GET /api/calendar/annotations/`

Return observances and calendar overlays overlapping the inclusive date range. Separate from scheduled activities.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user whose `profile.role` is exactly `Marketing Team Member` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `start_date` | string | yes | Range start, ISO date `YYYY-MM-DD` |
| `end_date` | string | yes | Range end, ISO date `YYYY-MM-DD`, inclusive |

`start_date` must not be after `end_date`.

**Request body:** none.

**Success:** `200`

```json
{
  "observances": [
    {
      "id": "string — observance UUID",
      "name": "string",
      "date": "string — YYYY-MM-DD"
    }
  ],
  "overlays": [
    {
      "id": "string — overlay UUID",
      "label": "string",
      "color": "string — #RRGGBB",
      "start_date": "string — YYYY-MM-DD",
      "end_date": "string — YYYY-MM-DD"
    }
  ]
}
```

Observances: `date` within the inclusive range. Overlays: stored range overlaps the request; response keeps original `start_date`, `end_date`, `label`, and `color`.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — missing/malformed `start_date`/`end_date`; `start_date must not be after end_date.` |
| `401` | Not authenticated / invalid token / inactive user |
| `403` | Calendar permission denied (see activities list) |
| `500` | `{ "detail": "Calendar annotations retrieval failed.", "code": "server_error" }` |
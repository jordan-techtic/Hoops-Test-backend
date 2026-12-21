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
5. **Revocation on password change** — tokens carry a hash of the user's password hash (Simple JWT `CHECK_REVOKE_TOKEN`, claim `hash_password`). After `POST /api/me/password/`, every access and refresh token issued before the change is rejected with `401` `code` `password_changed`. The password-change response contains a fresh `access`/`refresh` pair; the client should store it to stay signed in.
6. **Inactive accounts** — a valid token for a user whose account was disabled is rejected by authentication with `401` `{ "detail": "User is inactive", "code": "user_inactive" }` on every authenticated endpoint. Login (`/api/auth/token/`) for an inactive account fails with `401` `no_active_account`.
7. **Last activity** — `profile.last_active_at` (shown in the manage-users list) is updated on token obtain, token refresh and authenticated API requests, at most once per 5 minutes per user.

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

`code` is the code carried by the error (e.g. `not_authenticated`, `token_not_valid`, `user_inactive`, `password_changed`, `no_active_account`, `permission_denied`, `not_found`, `conflict`, `invalid`, `server_error`). When an error already has a `detail`/`code` structure (Simple JWT token errors), those inner values are used as-is.

Field validation errors (`400`) use `code` `invalid`. The `detail` string is a single flattened message of the form `"<field>: <message>"`, joined with spaces when several fields fail (e.g. `"current_password: Incorrect password."`). Non-field messages are returned without a prefix (e.g. `"Invalid JSON object."`). See `api.exceptions.api_exception_handler`.

**Unhandled exceptions:** `500`, `{ "detail": "An unexpected error occurred.", "code": "server_error" }`. The exception is logged with its traceback on the server.

**Not found:** `404`, `{ "detail": "Not found.", "code": "not_found" }` — for unknown routes (Django `handler404`) and for API views that raise `Http404`.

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
| `401` | `{ "detail": "No active account found with the given credentials", "code": "no_active_account" }` — invalid username/password or inactive user |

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
| `401` | `code` `token_not_valid` — malformed, invalid or expired refresh token (e.g. `{ "detail": "Token is invalid", "code": "token_not_valid" }`) |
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
| `401` | `{ "detail": "Given token not valid for any token type", "code": "token_not_valid" }` — malformed, invalid, or expired access token |
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` — account disabled |
| `401` | `{ "detail": "The user's password has been changed.", "code": "password_changed" }` — token issued before the last password change |
| `401` | `code` `user_not_found` — the token's user no longer exists |

---

### `GET /api/me/profile/`

Return the authenticated user's profile.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Extra** | User must be active (`is_active`); inactive users get `401` `user_inactive` from authentication |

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
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` — account disabled |
| `500` | `{ "detail": "Profile retrieval failed.", "code": "server_error" }` |

---

### `PATCH /api/me/profile/`

Partially update the authenticated user's profile. The profile `role` cannot be changed through this endpoint (assign roles from Django admin or management commands). Only the submitted columns are written (`first_name`/`last_name`/`email` on the user; `phone`/`bio` plus `updated_at` on the profile), so account status, password, permissions, role and activity timestamps are never overwritten by self-service updates.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token; user must be active |

**Path / query parameters:** none.

**Request body (JSON):** all fields optional; at least one recognized field may be sent. Unknown keys are rejected.

| Field | Type | Constraints |
| --- | --- | --- |
| `first_name` | string | max length 150, may be blank |
| `last_name` | string | max length 150, may be blank |
| `email` | string | valid email, max length 254, cannot be blank if present; must be unique among users (case-insensitive) |
| `phone` | string | max length 50, may be blank |
| `bio` | string | may be blank |

**Success:** `200` — same profile object shape as `GET /api/me/profile/` (including refreshed `updated_at` when fields were saved).

If the body is valid but contains no recognized fields (e.g. `{}`), the server returns the current profile without persisting changes (`200`).

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — invalid JSON object, unknown fields, invalid/blank `email`, or other serializer errors |
| `401` | Not authenticated / bad token |
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` — account disabled |
| `409` | `{ "detail": "A user with that email already exists.", "code": "conflict" }` — email taken by another user (case-insensitive; also enforced by a unique database index) |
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
  "detail": "Password changed.",
  "access": "string — new JWT access token",
  "refresh": "string — new JWT refresh token"
}
```

All tokens issued before the change (including the one used for this request) are revoked and return `401` `password_changed`. Replace the stored tokens with `access`/`refresh` from this response.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — wrong `current_password`, blank `new_password`, or `confirm_password` mismatch (flattened `detail` mentions the field) |
| `401` | Not authenticated / bad token |
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` — account disabled |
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
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` — account disabled |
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

**Success:** `200` — binary image body; `Content-Type` is the file's real type guessed from its name (e.g. `image/png`, `image/jpeg`; `application/octet-stream` if unknown). `Cache-Control: private, no-cache`.

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Not authenticated / bad token |
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` — account disabled |
| `403` | `{ "detail": "You may only access your own avatar.", "code": "permission_denied" }` — authenticated active user requesting another user's `user_id` |
| `404` | `{ "detail": "Not found.", "code": "not_found" }` — no profile, no avatar set, or the avatar file is missing from storage |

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
| `search` | string | no | Split on whitespace; every term must match (case-insensitive substring) `first_name`, `last_name`, or `email`. E.g. `Jane Doe` matches first name Jane and last name Doe |
| `role` | string | no | Exact match on `profile.role` |
| `status` | string | no | `active` (`is_active=true`) or `inactive` (`is_active=false`) |
| `page` | string | no | Positive integer in ASCII digits without leading zeros, default `1`; page size is fixed at 6 |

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
| `400` | `code` `invalid` — `detail` is one of: `Invalid status filter.`, `Invalid page: must be a positive whole number (1, 2, 3, ...).`, `Page out of range.` |
| `401` | Not authenticated / bad token |
| `403` | `{ "detail": "You do not have permission to manage users.", "code": "permission_denied" }` — missing `can_manage_users` |
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` — manager account disabled |
| `500` | `{ "detail": "User list retrieval failed.", "code": "server_error" }` |

---

### `POST /api/manage-users/invitations/`

Submit an invitation for a new team member email. Persists a `UserInvitation` (status `submitted`) and sends an invitation email through Django's email backend (`users.delivery.EmailInvitationDelivery`; configure `EMAIL_*` and `DEFAULT_FROM_EMAIL`, console backend by default). The invitee's address is not written to the logs.

Accepting an invitation (sign-up from the email) is **out of scope**: the API has no accept endpoint, and an administrator creates the invitee's account separately.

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
| `409` | `{ "detail": "An invitation for that email is already pending.", "code": "conflict" }` — a `submitted` invitation already exists for that email (case-insensitive; enforced by a unique database constraint) |
| `500` | `{ "detail": "Invitation submission failed.", "code": "server_error" }` — email could not be sent or unexpected failure; invitation row is rolled back |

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

---

### `GET /api/calendar/activities/`

List scheduled activities whose inclusive date range overlaps the requested inclusive calendar range. Only activities with `status` `scheduled` are returned. A missing stored end date is treated as the start date for overlap. Results are ordered by `start_date` then `id`, with no pagination. The `count` is the number of activities in `results` after any type filter.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user whose profile `role` is exactly `Marketing Team Member` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `start` | string | yes | Range start, ISO date `YYYY-MM-DD` |
| `end` | string | yes | Range end, ISO date `YYYY-MM-DD`, inclusive; must be on or after `start` |
| `activity_type` | string | no | When set, only `content` is supported |

The inclusive span from `start` through `end` must not exceed 366 days.

**Request body:** none.

**Success:** `200`

```json
{
  "count": "integer — number of items in results",
  "results": [
    {
      "id": "string — activity UUID",
      "title": "string",
      "start_date": "string — ISO date YYYY-MM-DD",
      "end_date": "string | null — ISO date YYYY-MM-DD",
      "campaign_code": "string",
      "activity_type": "string — e.g. content, promotion, focus"
    }
  ]
}
```

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — missing or malformed `start`/`end`, `start` after `end`, range longer than 366 inclusive days, or unsupported `activity_type` |
| `401` | Not authenticated / bad token |
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` — account disabled |
| `403` | `{ "detail": "You do not have permission to access calendar data.", "code": "permission_denied" }` — profile role is not `Marketing Team Member` |
| `500` | `{ "detail": "Activity list retrieval failed.", "code": "server_error" }` |

---

### `GET /api/calendar/activities/{activity_id}/`

Return overlay fields and metrics stored on one scheduled activity. Each value comes only from that activity's row; missing data is `null`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user whose profile `role` is exactly `Marketing Team Member` |

**Path parameters:**

| Name | Type | Description |
| --- | --- | --- |
| `activity_id` | UUID string | Activity primary key |

**Query parameters:** none.

**Request body:** none.

**Success:** `200`

```json
{
  "id": "string — activity UUID",
  "title": "string",
  "start_date": "string — ISO date YYYY-MM-DD",
  "end_date": "string | null — ISO date YYYY-MM-DD",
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
    "estimated_revenue": "null or { \"amount\": \"decimal string\", \"currency\": \"ISO-4217 code\" }",
    "conversion_metric": "null or { \"value\": \"decimal string\", \"unit\": \"percent\" }"
  }
}
```

`estimated_revenue` is `null` when amount or currency is missing. `conversion_metric.value` is a percentage (not a 0–1 fraction).

**Errors:**

| Status | Body |
| --- | --- |
| `401` | Not authenticated / bad token |
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` — account disabled |
| `403` | Permission denied — profile role is not `Marketing Team Member` |
| `404` | `{ "detail": "Scheduled activity not found.", "code": "not_found" }` — unknown id or activity is not `scheduled` |
| `500` | `{ "detail": "Activity detail retrieval failed.", "code": "server_error" }` |

---

### `GET /api/calendar/annotations/`

Return observances and background calendar overlays overlapping the requested inclusive date range. These records are separate from scheduled activities and do not affect the activity list `count`.

| | |
| --- | --- |
| **Auth** | Required — Bearer access token |
| **Permission** | Active user whose profile `role` is exactly `Marketing Team Member` |

**Query parameters:**

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `start_date` | string | yes | Range start, ISO date `YYYY-MM-DD` |
| `end_date` | string | yes | Range end, ISO date `YYYY-MM-DD`, inclusive; must be on or after `start_date` |

**Request body:** none.

**Success:** `200`

```json
{
  "observances": [
    {
      "id": "string — observance UUID",
      "name": "string",
      "date": "string — ISO date YYYY-MM-DD"
    }
  ],
  "overlays": [
    {
      "id": "string — overlay UUID",
      "label": "string",
      "color": "string — #RRGGBB hex",
      "start_date": "string — ISO date YYYY-MM-DD",
      "end_date": "string — ISO date YYYY-MM-DD"
    }
  ]
}
```

Observances are included when `date` falls within the inclusive `start_date`–`end_date` range. Overlays are included when their stored range overlaps the request range; returned overlay objects keep their original `start_date`, `end_date`, `label` and `color`.

**Errors:**

| Status | Body |
| --- | --- |
| `400` | `code` `invalid` — missing or malformed `start_date`/`end_date`, or `start_date` after `end_date` |
| `401` | Not authenticated / bad token |
| `401` | `{ "detail": "User is inactive", "code": "user_inactive" }` — account disabled |
| `403` | `{ "detail": "You do not have permission to access calendar data.", "code": "permission_denied" }` |
| `500` | `{ "detail": "Calendar annotations retrieval failed.", "code": "server_error" }` |
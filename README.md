# Hoops-Test-backend

Django REST API backend for the Hoops project. The React (Vite) frontend lives in a separate repository; this service exposes JSON APIs with JWT authentication and PostgreSQL.

## Prerequisites

- Python 3.12+
- PostgreSQL 16+ (local install or Docker)

## Run locally

From the repository root:

```bash
# 1. Start PostgreSQL (Docker)
docker compose up -d db

# 2. Install the backend
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Configure the environment
cp env.example .env
# Edit .env: database credentials, SECRET_KEY, FRONTEND_ORIGIN, email settings

# 4. Create the schema
python manage.py migrate

# 5. Create the first account and let it manage users
python manage.py createsuperuser
python manage.py grant_user_manager <username>

# 6. Start the development server
python manage.py runserver
```

The API listens at `http://127.0.0.1:8000/`. Sign in with `POST /api/auth/token/` using the username and password from `createsuperuser`.

### The first user manager

Access to `/api/manage-users/*` requires `can_manage_users` on the user's profile; the profile `role` field does **not** grant it. Grant it from the command line:

```bash
python manage.py grant_user_manager <username>
```

The command creates the user's profile if it is missing and is safe to run more than once. That manager can then enable or disable other accounts through the API, and can also manage categories, holidays, and activity types (`/api/management/categories`, `/api/management/holidays`, `/api/management/activity-types`).

### Calendar access and data

Calendar APIs require the profile `role` **Marketing Team Member**. Assign it from the command line (users cannot set their own role from `PATCH /api/me/profile/`):

```bash
python manage.py grant_marketing_team_member <username>
```

Populate scheduled activities, observances, and overlays with either:

- **Django admin** (`/admin/`) — register models under *Calendar* after signing in as a staff user (`createsuperuser`).
- **JSON import** for bulk loads:

```bash
python manage.py import_calendar_data path/to/calendar.json
```

The JSON file may contain `activities`, `observances`, and `overlays` arrays. See the command help for field names. Profile `role` (including Marketing Team Member) can also be edited on a user's profile in Django admin.

## Environment variables

Copy `backend/env.example` to `backend/.env` and adjust as needed.

| Variable | Description |
| --- | --- |
| `SECRET_KEY` | Django secret key. **Required when `DEBUG=False`** — startup fails without it. An insecure development key is used only when `DEBUG=True`. |
| `DEBUG` | Enable debug mode (`True`/`False`, default `False`) |
| `ALLOWED_HOSTS` | Comma-separated hostnames |
| `DATABASE_HOST` | PostgreSQL host |
| `DATABASE_PORT` | PostgreSQL port |
| `DATABASE_NAME` | Database name |
| `DATABASE_USER` | Database user |
| `DATABASE_PASSWORD` | Database password. **Required when `DEBUG=False`** — startup fails without it. A local development default (`hoops`) is used only when `DEBUG=True`. |
| `FRONTEND_ORIGIN` | Vite React app origin for CORS (e.g. `http://localhost:5173`); also used in invitation emails |
| `EMAIL_BACKEND` | Django email backend. Default `django.core.mail.backends.console.EmailBackend` (prints emails to the server log). Use `django.core.mail.backends.smtp.EmailBackend` for real delivery. |
| `EMAIL_HOST` / `EMAIL_PORT` | SMTP server (default `localhost` / `25`) |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | SMTP credentials |
| `EMAIL_USE_TLS` | Use STARTTLS (`True`/`False`, default `False`) |
| `DEFAULT_FROM_EMAIL` | Sender address for invitation emails |
| `INVITATION_DELIVERY_BACKEND` | Optional. Dotted path of the invitation delivery class (default `users.delivery.EmailInvitationDelivery`) |
| `LOG_LEVEL` | Logging level (`INFO`, `DEBUG`, etc.) |

## API endpoints

All paths are under `/api/`. Request and response shapes: [`docs/api-contract.md`](docs/api-contract.md).

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health/` | Public | Health and database connectivity |
| `POST` | `/api/auth/token/` | Public | Obtain JWT access/refresh pair |
| `POST` | `/api/auth/token/refresh/` | Public | Refresh access token |
| `GET` | `/api/auth/status/` | Bearer JWT | Verify authentication |
| `GET` | `/api/me/profile/` | Bearer JWT | Own profile |
| `PATCH` | `/api/me/profile/` | Bearer JWT | Update own profile |
| `POST` | `/api/me/password/` | Bearer JWT | Change own password (returns a new token pair; old tokens stop working) |
| `GET` | `/api/me/password/last-updated/` | Bearer JWT | When the password was last changed |
| `GET` | `/api/media/private/avatars/<user_id>/` | Bearer JWT (owner only) | Own avatar image |
| `GET` | `/api/manage-users/users/` | Bearer JWT + `can_manage_users` | Paginated user list (6 per page), search and filters |
| `POST` | `/api/manage-users/invitations/` | Bearer JWT + `can_manage_users` | Invite a team member by email |
| `PATCH` | `/api/manage-users/users/<user_id>/status/` | Bearer JWT + `can_manage_users` | Enable/disable an account |
| `GET` | `/api/management/categories` | Bearer JWT + `can_manage_users` | Paginated category list (6 per page), name search, optional `active_only` |
| `POST` | `/api/management/categories` | Bearer JWT + `can_manage_users` | Create a category |
| `PATCH` | `/api/management/categories/<id>` | Bearer JWT + `can_manage_users` | Edit name, description, or status |
| `PATCH` | `/api/management/categories/<id>/status` | Bearer JWT + `can_manage_users` | Set category active/inactive |
| `DELETE` | `/api/management/categories/<id>` | Bearer JWT + `can_manage_users` | Delete an unreferenced category |
| `GET` | `/api/management/holidays` | Bearer JWT + `can_manage_users` | Paginated holiday list (6 per page), name search |
| `POST` | `/api/management/holidays` | Bearer JWT + `can_manage_users` | Create a dated holiday |
| `PATCH` | `/api/management/holidays/<id>` | Bearer JWT + `can_manage_users` | Edit name, dates, or status |
| `PATCH` | `/api/management/holidays/<id>/status` | Bearer JWT + `can_manage_users` | Set holiday active/inactive |
| `DELETE` | `/api/management/holidays/<id>` | Bearer JWT + `can_manage_users` | Delete a holiday |
| `POST` | `/api/management/holidays/import` | Bearer JWT + `can_manage_users` | Atomically import holidays from CSV |
| `GET` | `/api/management/activity-types` | Bearer JWT + `can_manage_users` | Paginated activity type list (6 per page), name search |
| `POST` | `/api/management/activity-types` | Bearer JWT + `can_manage_users` | Create an activity type (name, optional icon, category, description, color) |
| `PATCH` | `/api/management/activity-types/<id>` | Bearer JWT + `can_manage_users` | Edit name, icon, description, category, color, or status |
| `PATCH` | `/api/management/activity-types/<id>/status` | Bearer JWT + `can_manage_users` | Set activity type active/inactive |
| `DELETE` | `/api/management/activity-types/<id>` | Bearer JWT + `can_manage_users` | Delete an unreferenced activity type |
| `GET` | `/api/calendar/activities/` | Bearer JWT + Marketing Team Member role | List scheduled activities in an inclusive date range |
| `GET` | `/api/calendar/activities/<activity_id>/` | Bearer JWT + Marketing Team Member role | Activity overlay details and metrics |
| `GET` | `/api/calendar/annotations/` | Bearer JWT + Marketing Team Member role | Observances and background calendar overlays for a date range |

Calendar routes require the authenticated user's profile `role` to be exactly `Marketing Team Member` (the profile `role` field does not grant user management).

Error responses use JSON: `{"detail": "<message>", "code": "<code>"}`. Category, holiday, and activity-type create/edit/status field validation uses `{"errors": {"<field>": ["<message>"]}}`. Holiday CSV import row failures use `{"row_errors": [{"row": <n>, "field": "<field>", "message": "<message>"}]}`.

A category that is referenced by an activity type cannot be deleted (`409`); it can still be disabled. An activity type referenced by a scheduled calendar activity cannot be deleted (`409`); disabling it leaves the reference intact. Duplicate category, holiday, and activity-type names are allowed. CSV import treats the same trimmed holiday name plus start and end dates as a duplicate (status is ignored for that comparison) and rejects the whole file.

Creating an activity type accepts `name` (the panel Title) plus optional `icon`, `description`, `category_id`, and `color` in one request. Invalid panel values create no record. New records start active.

**Invitations:** creating an invitation stores it and sends an invitation email through Django's email backend. Accepting an invitation (sign-up from the email) is **out of scope** for this backend: an administrator creates the account (e.g. Django admin or `createsuperuser`) after inviting.

## Tests and lint

Run from the `backend/` directory with the virtual environment activated:

```bash
pytest            # or: python manage.py test
ruff check .
python manage.py makemigrations --check --dry-run
```

`api/tests/test_e2e_api.py` calls every documented `/api/` endpoint (success and main error cases) against the test database, so the test command is the proof that the whole API works together.

Tests use `config.test_settings`:

- If any `DATABASE_*` variable is set (environment or `backend/.env`), the suite uses that PostgreSQL server (Django creates a separate `test_…` database).
- Otherwise a throwaway PostgreSQL server is started automatically for the test session only (requires PostgreSQL server binaries on `PATH`). Production and other `manage.py` commands never use this throwaway server.
- Uploaded files go to a temporary `MEDIA_ROOT` that is deleted afterwards; tests never write into the repository.
- Emails are captured in memory (`django.core.mail.outbox`).

## Production

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:8000
```

Install `gunicorn` in your deployment environment separately. Set `DEBUG=False`, a strong `SECRET_KEY`, `ALLOWED_HOSTS`, and SMTP email settings. Uploaded avatars are stored under `backend/media/` (ignored by git); use persistent storage in deployments.

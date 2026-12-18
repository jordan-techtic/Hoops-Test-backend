# Hoops-Test-backend

Django REST API backend for the Hoops project. The React (Vite) frontend lives in a separate repository; this service exposes JSON APIs with JWT authentication and PostgreSQL.

## Prerequisites

- Python 3.12+
- PostgreSQL 16+ (local install or Docker)

## Quick start

From the repository root:

```bash
# Start PostgreSQL (Docker)
docker compose up -d db

# Backend setup
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp env.example .env
# Edit .env if your database host, port, or credentials differ

python manage.py migrate
python manage.py runserver
```

The API listens at `http://127.0.0.1:8000/`.

## Environment variables

Copy `backend/env.example` to `backend/.env` and adjust as needed.

| Variable | Description |
| --- | --- |
| `SECRET_KEY` | Django secret key |
| `DEBUG` | Enable debug mode (`True`/`False`) |
| `ALLOWED_HOSTS` | Comma-separated hostnames |
| `DATABASE_HOST` | PostgreSQL host |
| `DATABASE_PORT` | PostgreSQL port |
| `DATABASE_NAME` | Database name |
| `DATABASE_USER` | Database user |
| `DATABASE_PASSWORD` | Database password |
| `FRONTEND_ORIGIN` | Vite React app origin for CORS (e.g. `http://localhost:5173`) |
| `LOG_LEVEL` | Logging level (`INFO`, `DEBUG`, etc.) |

## API skeleton

See [`docs/api-contract.md`](docs/api-contract.md) for request and response shapes.

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health/` | Public | Health and database connectivity |
| `POST` | `/api/auth/token/` | Public | Obtain JWT access/refresh pair |
| `POST` | `/api/auth/token/refresh/` | Public | Refresh access token |
| `GET` | `/api/auth/status/` | Bearer JWT | Verify authentication |

Error responses use JSON: `{"detail": "<message>", "code": "<code>"}`.

## Development commands

Run from the `backend/` directory with the virtual environment activated:

```bash
# Apply migrations
python manage.py migrate

# Development server
python manage.py runserver

# Lint
ruff check .

# Tests
pytest
```

Tests use pytest and pytest-django. With `backend/.env` configured and PostgreSQL running (e.g. via Docker Compose), the suite uses that database. Without a `.env` file, tests automatically start an ephemeral PostgreSQL instance for the session.

## Production

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:8000
```

Install `gunicorn` in your deployment environment separately.
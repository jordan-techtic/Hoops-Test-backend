# Hoops-Test-backend

Production-oriented FastAPI backend (PostgreSQL, JWT, Alembic).

## Stack

- FastAPI + uvicorn
- SQLAlchemy 2 async (`asyncpg`)
- Alembic migrations
- JWT (`python-jose`)
- loguru logging, slowapi rate limiting
- pytest + httpx

## Configuration

Copy `.env.example` to `.env`. Required core variables:

- `DATABASE_URL` — PostgreSQL URL (sync form; app upgrades to `postgresql+asyncpg`)
- `PORT` — HTTP port (default `8000`)
- `CORS_ORIGINS` — JSON array or comma-separated origins
- `JWT_SECRET`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `AUTH_STRATEGY`

SendGrid / Stripe: see variables in `.env.example` (from integration ticket).

## Run

```bash
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

- OpenAPI: http://localhost:8000/api/v1/docs
- Health: http://localhost:8000/api/v1/health (canonical) or http://localhost:8000/health (legacy)

## Database

```bash
python scripts/verify_db.py
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

## Tests

```bash
pip install -r requirements.txt
# or: pip install -e ".[dev]"
pytest
```

## SendGrid rollback

[docs/runbooks/sendgrid_configuration_rollback.md](docs/runbooks/sendgrid_configuration_rollback.md)
# CLAUDE.md

Guidance for AI assistants working in this repository.

## Project Overview

A production-oriented **RESTful Banking API** built with **FastAPI**. It covers
account-holder profiles (KYC), accounts, transactions, transfers, cards, and
statements, secured with JWT authentication and resource-ownership checks.

**Tech stack**
- **Framework:** FastAPI 0.109 + Uvicorn (ASGI)
- **ORM / DB:** SQLAlchemy 2.0 — SQLite by default, PostgreSQL-ready via `DATABASE_URL`
- **Migrations:** Alembic 1.13
- **Auth:** JWT (python-jose, HS256) + password hashing (passlib/bcrypt)
- **Validation:** Pydantic 2.x + pydantic-settings
- **Logging:** structured JSON via `python-json-logger`
- **Testing:** pytest (+ pytest-cov, pytest-asyncio, httpx)
- **Python:** 3.10+ (Docker image uses 3.11-slim)

All dependencies are pinned in `requirements.txt`.

## Repository Structure

```
banking-api/
├── app/
│   ├── main.py              # FastAPI app: lifespan, CORS, exception handler, router includes
│   ├── core/
│   │   ├── config.py        # Pydantic BaseSettings (loads .env)
│   │   ├── database.py      # engine, SessionLocal, Base, get_db() dependency
│   │   ├── security.py      # password hashing + JWT create/decode
│   │   ├── dependencies.py  # OAuth2 scheme + get_current_user()
│   │   └── logging.py       # JSON logging setup
│   ├── models/              # SQLAlchemy ORM: user, account_holder, account,
│   │                        #   transaction, card, statement (+ string enums)
│   ├── schemas/             # Pydantic DTOs (request/response); common.py has APIResponse[T]
│   ├── api/routes/          # Endpoint handlers, one module per domain
│   │   ├── auth.py          # signup, login
│   │   ├── account_holders.py, accounts.py, transactions.py,
│   │   ├── transfers.py, cards.py, statements.py
│   │   └── health.py        # /health, /ready, /live
│   └── services/            # Business logic, one service per domain
├── alembic/
│   ├── env.py               # imports all models, reads DATABASE_URL from settings
│   └── versions/            # migrations (YYYYMMDD_HHMMSS_NNN_slug.py)
├── tests/
│   ├── conftest.py          # fixtures: in-memory SQLite (StaticPool) + sample entities
│   ├── unit/                # service-layer tests
│   └── integration/         # API endpoint tests
├── Dockerfile               # multi-stage, non-root user
├── docker-compose.yml       # dev setup with SQLite volume
├── requirements.txt
└── .env.example
```

## Architecture & Conventions

- **Layered design:** routes (`app/api/routes`) → services (`app/services`) →
  models (`app/models`). Keep business logic in services; routes stay thin and
  handle HTTP/validation only.
- **Dependency injection:** use FastAPI `Depends()` for the DB session
  (`get_db`), the current user (`get_current_user`), and config.
- **API prefix:** all domain routers are mounted under `/api/v1`. Health routes
  are unauthenticated; everything else requires a valid JWT.
- **Responses:** wrap payloads in the generic `APIResponse[T]` schema
  (`success`, `message`, `data`). Errors go through the global exception handler
  and `HTTPException`.
- **Resource ownership:** always verify the authenticated user owns a resource
  before returning or mutating it (e.g. account belongs to the requesting
  account holder). This is a security invariant — do not regress it.
- **Money:** use `Decimal` (precision 15, scale 2). Never use floats for amounts.
- **Enums:** account/transaction/card types and statuses are string enums on the
  models — reuse them rather than raw strings.
- **Style:** PEP 8, type hints throughout (`list[T]`, `dict[...]`), docstrings on
  public functions/classes. `black` + `flake8` are the expected tools.

## Development Workflows

**Setup**
```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then set a real SECRET_KEY
```

**Run locally**
```bash
DEBUG=true uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
# interactive docs at http://localhost:8000/docs (DEBUG only)
```

**Tests** (run after every change before claiming completion)
```bash
pytest                              # all tests
pytest --cov=app --cov-report=html  # with coverage
pytest tests/unit/test_auth_service.py -v
```

**Migrations**
```bash
alembic revision --autogenerate -m "describe change"   # after editing models
alembic upgrade head
alembic downgrade -1
```
Tables are also auto-created on app startup via `Base.metadata.create_all()`, but
schema changes should go through Alembic.

**Docker**
```bash
docker-compose up                                   # dev (SQLite volume)
docker build -t banking-api:latest .
docker compose exec api alembic upgrade head        # run migrations in container
```

**Lint/format**
```bash
black app/ && flake8 app/
```

## Configuration

Settings live in `app/core/config.py` and load from `.env`. See `.env.example`
for the full list. Key variables:

| Var | Default | Notes |
|-----|---------|-------|
| `DEBUG` | `false` | enables `/docs`, permissive CORS, reload |
| `ENVIRONMENT` | `production` | |
| `DATABASE_URL` | `sqlite:///./banking.db` | switch to PostgreSQL for prod |
| `SECRET_KEY` | placeholder | **must** be changed in prod (`python -c "import secrets; print(secrets.token_urlsafe(64))"`) |
| `ALGORITHM` | `HS256` | JWT signing |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | |
| `LOG_LEVEL` / `LOG_FORMAT` | `INFO` / `json` | |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | |

## Security Notes

`SECURITY.md` documents the model in full. Implemented: bcrypt hashing, JWT with
expiry, ownership validation, JSON audit-friendly logging. **Known gaps** to keep
in mind (see `ROADMAP.md`): no token revocation/blacklist, no rate limiting,
SQLite (unencrypted) by default, no MFA. Don't present these as solved. When
touching auth, transactions, or card data, treat correctness and ownership checks
as critical.

## Reference Docs

- `README.md` — API usage, endpoints, curl workflows, password rules, interest rates
- `SECURITY.md` — security posture, OWASP coverage, hardening recommendations
- `DOCKER.md` — Docker Compose, production compose, Kubernetes manifests
- `ROADMAP.md` — planned features and priorities

## Git

Work on branch `claude/claude-md-docs-bk8Nx`. Run `pytest` before committing.
Don't open a PR unless explicitly asked.

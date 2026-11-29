# Enterprise Employee Management System (EEMS)

A production-style, modular **Enterprise Employee Management System** backend built with **FastAPI**, **SQLAlchemy 2.0 (async)**, **PostgreSQL**, **Alembic**, **Redis**, **Celery**, **Pytest**, **Docker**, **GitHub Actions**, and **AWS ECS Fargate** infrastructure-as-code.

## Features

- **Authentication & Security**: User registration, login/logout, JWT access tokens, refresh token rotation with reuse/family revocation, bcrypt password hashing, single-use password reset tokens, Redis-backed rate limiting, CORS, and full audit logging.
- **Role-Based Access Control (RBAC)**: Built-in `super_admin`, `hr_admin`, `manager`, and `employee` roles plus dynamic custom roles and granular permission enforcement.
- **Employee Management**: Full CRUD, search/filtering/sorting/pagination, soft deactivation & hard deletion, and validated employee document uploads.
- **Department Management**: Department CRUD, manager assignment, and employee-to-department assignment.
- **Attendance Tracking**: Daily check-in/check-out, duplicate prevention, working hours calculation, and attendance history.
- **Leave Management**: Annual leave balance allocation, leave application with overlap detection and business-day calculation, manager/HR approval & rejection workflows, cancellation, and automated notifications.
- **Payroll**: Salary structures (basic salary, allowances, deductions), monthly payroll record generation (individual & batch async via Celery), payment status tracking, and strict RBAC protection.
- **Performance Management**: Performance reviews, structured goals, 1–5 ratings, manager feedback, and employee acknowledgement.
- **Notifications & Background Tasks**: In-app notifications + Celery workers for asynchronous email delivery, leave status alerts, batch payroll generation, and Celery Beat scheduled reminders.
- **Reports & Audit Logs**: Employee headcount, attendance, leave, and payroll reports plus immutable audit log queries.

## Technology Stack

- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (Async), Alembic
- **Database & Cache**: PostgreSQL 16, Redis 7
- **Background Processing**: Celery 5 + Celery Beat
- **Security**: PyJWT, bcrypt, SHA-256 hashed refresh/reset tokens
- **Observability**: Structured JSON logging (`structlog`) + `X-Request-ID` tracing
- **Testing & Quality**: Pytest, pytest-asyncio, HTTPX, pytest-cov, fakeredis, Ruff
- **DevOps & Cloud**: Docker, Docker Compose, GitHub Actions CI/CD, AWS CloudFormation (ECS Fargate, ALB, RDS PostgreSQL, ElastiCache Redis, ECR, Secrets Manager, CloudWatch)

## Architecture Diagram

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full component diagram.

```
Client ─▶ AWS ALB ─▶ FastAPI (Middleware ─▶ API v1 ─▶ Services ─▶ Repositories)
                                                  │                    │
                                                  ▼                    ▼
                                            Celery/Redis         PostgreSQL 16
```

## Folder Structure

```text
.
├── alembic/                  # Database migrations (env.py + versions/)
├── app/
│   ├── api/v1/               # REST endpoints (/api/v1/*) & RBAC dependencies
│   ├── core/                 # Settings, security, logging, rate limiter, exceptions
│   ├── db/                   # SQLAlchemy base, async/sync sessions, RBAC seeding
│   ├── middleware/           # RequestID logging & Redis rate-limit middleware
│   ├── models/               # 17 normalized SQLAlchemy 2.0 ORM models
│   ├── repositories/         # Data access & pagination repositories
│   ├── schemas/              # Pydantic v2 request/response schemas
│   ├── services/             # Business logic, transactions & audit logging
│   ├── tasks/                # Celery tasks (email, leave, payroll, reminders)
│   ├── utils/                # Pagination, safe storage, business-day helpers
│   ├── workers/              # Celery app & Beat schedule
│   └── main.py               # FastAPI app factory & lifespan
├── deploy/aws/               # AWS CloudFormation template & cost estimate
├── tests/                    # Pytest integration & unit test suite
├── .github/workflows/        # CI (lint + Postgres migrations + pytest) & CD
├── Dockerfile
├── docker-compose.yml
├── API_ENDPOINTS.md
├── ARCHITECTURE.md
├── DATABASE_SCHEMA.md
└── DEPLOYMENT.md
```

## Installation & Local Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env

# Run this command twice to generate two different values. Set one as POSTGRES_PASSWORD and the other as SECRET_KEY in .env:
python -c "import secrets; print(secrets.token_hex(32))"

# Keep FIRST_SUPERUSER_EMAIL and FIRST_SUPERUSER_PASSWORD empty unless you
# intentionally need a first admin account; use a unique private password.

# Run migrations (ensure PostgreSQL is running or configure DATABASE_URL)
alembic upgrade head

# Start API server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Docker Setup

```bash
docker compose up -d --build
```

Services started: `postgres`, `redis`, `migrate` (Alembic), `api` (`http://localhost:8000`), `celery-worker`, and `celery-beat`.

## Environment Variables

Copy [`.env.example`](.env.example) to `.env` and configure a unique `SECRET_KEY` (at least 32 characters) and `POSTGRES_PASSWORD` before running the app. Docker Compose now loads the private `.env` file and refuses to start without a PostgreSQL password. `FIRST_SUPERUSER_EMAIL` and `FIRST_SUPERUSER_PASSWORD` are optional and blank by default. Never commit `.env` files or reuse example credentials.

## API & Database Documentation

- Swagger UI: `/docs` | ReDoc: `/redoc`
- Endpoint Reference: [API_ENDPOINTS.md](API_ENDPOINTS.md)
- Database Schema & ERD: [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md)
- Architecture Guide: [ARCHITECTURE.md](ARCHITECTURE.md)
- Deployment Guide: [DEPLOYMENT.md](DEPLOYMENT.md)

## Testing & Linting

```bash
ruff check app tests
pytest --cov=app --cov-report=term-missing
```

## Deployment & Live URLs

- AWS Infrastructure Template: [`deploy/aws/cloudformation-eems.yaml`](deploy/aws/cloudformation-eems.yaml)
- Cost Estimate: [`deploy/aws/COST_ESTIMATE.md`](deploy/aws/COST_ESTIMATE.md)
- Live Backend URL: *Pending AWS authorization & deployment*
- Live Swagger Docs: *Pending AWS authorization & deployment*

## Screenshots

*Add Swagger UI / API client screenshots in `docs/screenshots/` after deployment.*

## Future Improvements

- Multi-tenant organization isolation (`tenant_id` row-level scoping)
- S3 presigned URL storage backend for employee documents
- SSO / OIDC enterprise identity provider integration (Okta, Google Workspace)
- Prometheus metrics exporter (`/metrics`) and OpenTelemetry tracing

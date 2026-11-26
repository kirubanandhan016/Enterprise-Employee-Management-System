# EEMS System Architecture

## Overview

The **Enterprise Employee Management System (EEMS)** uses a layered, modular backend architecture enforcing strict separation of concerns:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                             HTTP Clients                                │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ HTTPS / REST (/api/v1/*)
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                   Application Load Balancer (AWS ALB)                   │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    FastAPI Application (Uvicorn)                        │
│  ┌───────────────┐  ┌──────────────────┐  ┌──────────────────────────┐  │
│  │ RequestID MW  │─▶│ RateLimiter MW   │─▶│ CORS & Exception Handler │  │
│  └───────────────┘  └──────────────────┘  └──────────────────────────┘  │
│                                    │                                    │
│  ┌─────────────────────────────────▼─────────────────────────────────┐  │
│  │               API Routers (app/api/v1/*) + RBAC Deps              │  │
│  └─────────────────────────────────┬─────────────────────────────────┘  │
│                                    ▼                                    │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                   Service Layer (app/services/*)                  │  │
│  │  Auth · RBAC · Employee · Dept · Attendance · Leave · Payroll     │  │
│  └──────────────┬───────────────────────────────────────┬────────────┘  │
│                 ▼                                       ▼               │
│  ┌──────────────────────────────┐        ┌───────────────────────────┐  │
│  │ Repositories (SQLAlchemy 2)  │        │  Celery Task Dispatch     │  │
│  └──────────────┬───────────────┘        └──────────────┬────────────┘  │
└─────────────────┼───────────────────────────────────────┼───────────────┘
                  │                                       │
                  ▼                                       ▼
┌───────────────────────────────────┐    ┌────────────────────────────────┐
│   PostgreSQL 16 (RDS / Docker)    │    │    Redis 7 (ElastiCache)       │
│  17 normalized tables + Alembic   │    │  Rate Limit · Broker · Backend │
└─────────────────▲─────────────────┘    └────────────────┬───────────────┘
                  │                                       │
                  │       ┌───────────────────────────────▼─────────┐
                  └───────┤  Celery Worker & Beat (app/workers/*)   │
                          │  Emails · Leave Alerts · Batch Payroll  │
                          └─────────────────────────────────────────┘
```

## Layer Responsibilities

1. **Middleware (`app/middleware/`)**:
   - `RequestIDMiddleware`: Injects `X-Request-ID`, binds structured logging context, records request latency.
   - `RateLimitMiddleware`: Protects endpoints via Redis-backed window counters with graceful in-memory fallback.
2. **API & Dependencies (`app/api/`)**:
   - Thin route handlers validating request payloads with Pydantic v2, enforcing JWT + RBAC (`require_permissions`, `require_any_permission`, `require_roles`), and delegating business logic to services.
3. **Service Layer (`app/services/`)**:
   - Encapsulates transactions, domain validations, balance checks, payroll calculations, RBAC rules, audit logging, and background task triggering.
4. **Repository Layer (`app/repositories/`)**:
   - Encapsulates async SQLAlchemy 2.0 queries, allow-listed sorting, search predicates, and pagination.
5. **Models & Migrations (`app/models/`, `alembic/`)**:
   - Normalized relational schema using UUID primary keys, timezone-aware UTC timestamps, unique constraints, and indexes.
6. **Workers & Tasks (`app/workers/`, `app/tasks/`)**:
   - Celery workers with automatic retry backoff, dead-letter/failure signal logging, and Celery Beat scheduled reminders.

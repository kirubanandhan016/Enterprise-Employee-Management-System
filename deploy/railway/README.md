# Deploy EEMS on Railway

This guide describes how to deploy the existing Dockerized FastAPI backend to Railway. It is a deployment runbook, not evidence that a live service is already running.

## Railway service layout

Create these services in one Railway project:

1. **EEMS API** — deploy this GitHub repository using its root `Dockerfile`.
2. **EEMS Worker** — same repository/image, with the Celery worker start command.
3. **EEMS Beat** — same repository/image, with the Celery Beat start command.
4. **PostgreSQL** — Railway-managed PostgreSQL.
5. **Redis** — Railway-managed Redis-compatible service.

Use the same region where possible and private/internal networking for data services. Run only one Beat scheduler.

## 1. Connect the repository

- Create a Railway project and choose Deploy from GitHub Repo.
- Select `kirubanandhan016/Enterprise-Employee-Management-System`.
- Set the root directory to the repository root.
- Select the Dockerfile builder / root `Dockerfile`.
- Ensure the service listens on port `8000`. The app binds to `0.0.0.0:8000`.

Add PostgreSQL and Redis from Railway's database/service templates. Copy their private connection values from the Railway Variables panel.

## 2. Configure environment variables

Set the following variables on the API, Worker and Beat services. Use the private PostgreSQL host and credentials supplied by Railway.

| Variable | Value |
|---|---|
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `SECRET_KEY` | A unique random secret, at least 32 characters |
| `DATABASE_URL` | `postgresql+asyncpg://USER:PASSWORD@HOST:PORT/DBNAME` |
| `SYNC_DATABASE_URL` | `postgresql+psycopg2://USER:PASSWORD@HOST:PORT/DBNAME` |
| `REDIS_URL` | Railway Redis private connection URL |
| `CELERY_BROKER_URL` | Redis database 1, e.g. append `/1` to the Redis URL |
| `CELERY_RESULT_BACKEND` | Redis database 2, e.g. append `/2` to the Redis URL |
| `UPLOAD_DIR` | `/app/uploads` |

Railway may expose PostgreSQL connection details as separate variables or as a connection URL. Build both SQLAlchemy URLs from the same private host, port, database, username and password. The async URL must use `postgresql+asyncpg://`; the sync URL must use `postgresql+psycopg2://`. URL-encode reserved characters in credentials. Preserve the Redis URL's TLS scheme and connection options if Railway supplies them.

Do not copy a raw provider URL into `DATABASE_URL` unless it uses the required SQLAlchemy driver scheme. Do not use `localhost` for hosted database or Redis services.

Keep secrets in Railway Variables only. Do not commit `.env` or publish secret values in logs, screenshots or GitHub.

## 3. API service settings

- Start command: use the Dockerfile default, `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
- Set the service's public networking/domain and target container port `8000`.
- Configure the health check path as `/api/v1/health/live` if supported by the selected service settings.
- Set the environment variables listed above.

Run migrations before the API starts accepting traffic. Use Railway's pre-deploy command setting if available:

```bash
alembic upgrade head
```

Otherwise run the migration as a one-off command in the deployed service environment before the first API release. Avoid running migrations simultaneously from multiple replicas.

After deployment, verify the generated public domain:

- `https://YOUR-RAILWAY-DOMAIN/api/v1/health/live`
- `https://YOUR-RAILWAY-DOMAIN/api/v1/health`
- `https://YOUR-RAILWAY-DOMAIN/docs`

The readiness endpoint should show database and Redis connectivity.

## 4. Worker services

Create two additional services from the same repository and Dockerfile. Give both the same production environment variables.

**EEMS Worker start command**

```bash
celery -A app.workers.celery_app worker --loglevel=info --concurrency=2
```

**EEMS Beat start command**

```bash
celery -A app.workers.celery_app beat --loglevel=info
```

Only one Beat service should run. Inspect deployment logs for broker connection and task registration errors.

## 5. Persistent employee document uploads

The application writes files to `UPLOAD_DIR`. Container filesystems can be replaced during redeploys. Configure a persistent volume mounted at `/app/uploads` if supported by the Railway service and plan, or implement durable object storage before storing important employee documents. Confirm persistence by uploading a disposable test file and verifying it after a redeploy.

## 6. Production checklist

- Restrict `CORS_ORIGINS` to trusted frontend origins.
- Keep database and Redis access private.
- Configure SMTP for actual email delivery.
- Verify migrations, API health, worker logs and scheduled tasks.
- Review backups, storage persistence, service health and current Railway pricing/usage limits.
- Never publish test credentials or production secrets.

## Railway links

- [Railway documentation](https://docs.railway.com/)
- [Deploy from GitHub](https://docs.railway.com/guides/deployments)
- [Railway PostgreSQL](https://docs.railway.com/guides/postgresql)
- [Railway Redis](https://docs.railway.com/guides/redis)
- [Railway volumes](https://docs.railway.com/guides/volumes)

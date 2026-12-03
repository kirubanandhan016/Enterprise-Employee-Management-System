# Deploy EEMS on Render

This guide deploys the existing Dockerized FastAPI backend to Render. It does not claim that a deployment has already been performed.

## Services to create

EEMS needs separate processes for the API and Celery tasks:

1. **Web Service** — FastAPI API, using the repository's root `Dockerfile`.
2. **Background Worker** — Celery worker.
3. **Background Worker** — Celery Beat scheduler (run exactly one Beat instance).
4. **PostgreSQL** — managed Render PostgreSQL database.
5. **Key Value** — Redis-compatible managed service for rate limiting and Celery.

Use the same GitHub repository for the API and both worker services. Set the root directory to `.` and Dockerfile path to `./Dockerfile`.

## 1. Create the managed data services

- Create a PostgreSQL database in the same Render region as your app.
- Create a Redis-compatible Key Value service in the same region.
- Copy the **internal/private** connection details from each service dashboard. Prefer private networking; do not expose database or Redis ports publicly.

## 2. Configure environment variables

Set these variables on the Web Service and both worker services. Use the provider's internal database host, port, database name, username, and password.

| Variable | Value |
|---|---|
| `APP_ENV` | `production` |
| `DEBUG` | `false` |
| `SECRET_KEY` | A unique random secret, at least 32 characters |
| `DATABASE_URL` | `postgresql+asyncpg://USER:PASSWORD@HOST:PORT/DBNAME` |
| `SYNC_DATABASE_URL` | `postgresql+psycopg2://USER:PASSWORD@HOST:PORT/DBNAME` |
| `REDIS_URL` | Provider's private Redis URL |
| `CELERY_BROKER_URL` | Redis database 1, e.g. append `/1` to the Redis URL |
| `CELERY_RESULT_BACKEND` | Redis database 2, e.g. append `/2` to the Redis URL |
| `UPLOAD_DIR` | `/app/uploads` |

If the provider supplies a standard `postgres://` or `postgresql://` URL, convert its scheme to the SQLAlchemy driver schemes shown above while preserving its host, port, database and credentials. URL-encode reserved characters in usernames/passwords. If the Redis provider supplies a TLS URL (`rediss://`), use its TLS connection URL and verify the provider's certificate requirements.

Also configure optional SMTP variables if real email delivery is required. Leave the first-superuser variables empty unless you have a deliberate, secure bootstrap process.

**Do not** use `.env.example` values, local hostnames such as `localhost`, or example passwords in a hosted service. Never commit secrets.

## 3. Configure the Web Service

- Runtime: Docker.
- Branch: `main`.
- Dockerfile: `./Dockerfile`.
- Health check path: `/api/v1/health/live`.
- Expose the HTTP service on port `8000` (the Docker image listens on `0.0.0.0:8000`).
- Set the environment variables above.

Run database migrations before serving traffic. Use the platform's pre-deploy command feature if available and set it to:

```bash
alembic upgrade head
```

If your selected service plan does not support a pre-deploy command, run that migration as a one-off command using the same image and production environment before the first release. Do not run migrations concurrently from multiple replicas.

After deployment, verify:

- `https://YOUR-RENDER-SERVICE.onrender.com/api/v1/health/live`
- `https://YOUR-RENDER-SERVICE.onrender.com/api/v1/health`
- `https://YOUR-RENDER-SERVICE.onrender.com/docs`

The readiness endpoint should report both database and Redis health as expected.

## 4. Configure Celery services

Create two additional Render Background Worker services from the same repository and Dockerfile, with the same production environment variables:

**Celery worker start command**

```bash
celery -A app.workers.celery_app worker --loglevel=info --concurrency=2
```

**Celery Beat start command**

```bash
celery -A app.workers.celery_app beat --loglevel=info
```

Run exactly one Beat scheduler to avoid duplicate scheduled jobs. Check each service's logs after deployment.

## 5. Persistent uploads

The app stores uploaded employee documents under `UPLOAD_DIR`. A container's local filesystem may be ephemeral. Attach persistent storage mounted at `/app/uploads` if your Render plan and service type support it, or change the app to use durable object storage before accepting important uploads. Do not assume local container files survive redeploys.

## 6. Security and production checklist

- Use HTTPS (Render's service URL provides HTTPS); set restrictive `CORS_ORIGINS` to the real frontend origins.
- Keep PostgreSQL and Redis private.
- Use strong, unique secrets and rotate them if exposed.
- Configure SMTP if password-reset and notification email delivery is needed.
- Confirm backups, database retention, logs, worker health, and storage persistence.
- Review current Render plan limits and pricing before enabling paid services.

## Render links

- [Render documentation](https://render.com/docs)
- [Deploy a Docker service](https://render.com/docs/docker)
- [Render PostgreSQL](https://render.com/docs/databases)
- [Background workers](https://render.com/docs/background-workers)
- [Key Value](https://render.com/docs/key-value)

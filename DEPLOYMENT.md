# EEMS Deployment Guide

## 1. Local Docker Compose Deployment

1. Copy `.env.example` to `.env` and set two different strong values: `SECRET_KEY` (at least 32 characters) and `POSTGRES_PASSWORD`. Generate each with `python -c "import secrets; print(secrets.token_hex(32))"`. The `.env` file is required by Compose and must never be committed.
   ```powershell
   Copy-Item .env.example .env
   # Edit .env and paste the two generated values into the matching fields.
   ```
2. Build and start all services (`postgres`, `redis`, `migrate`, `api`, `celery-worker`, `celery-beat`):
   ```bash
   docker compose up -d --build
   ```
3. Verify containers and health:
   ```powershell
   docker compose ps
   Invoke-RestMethod http://localhost:8000/api/v1/health/live
   ```
   - Swagger UI: `http://localhost:8000/docs`
   - ReDoc: `http://localhost:8000/redoc`
   - API endpoint reference: [`API_ENDPOINTS.md`](API_ENDPOINTS.md)
   - Postman smoke-test collection: [`docs/postman/EEMS.postman_collection.json`](docs/postman/EEMS.postman_collection.json)

## 2. Render Deployment

See [`deploy/render/README.md`](deploy/render/README.md) for the complete Render setup. It covers the Docker web service, PostgreSQL, Redis-compatible Key Value, Celery worker, Celery Beat, migrations, health checks, and persistent uploads.

## 3. Railway Deployment

See [`deploy/railway/README.md`](deploy/railway/README.md) for the complete Railway setup. It covers the Docker API service, PostgreSQL, Redis, separate Celery processes, migrations, health checks, and persistent uploads.

## 4. Production AWS Deployment (ECS Fargate + RDS + ElastiCache)

> **Cost and security warning:** The repository's estimate is approximately USD $62.50/month before variable usage and taxes; actual pricing depends on region and account eligibility. The current CloudFormation template exposes the load balancer over HTTP (port 80) and does not configure TLS/HTTPS or a custom domain. Treat this as a portfolio/demo starting point, not a production-ready public deployment, until HTTPS, domain/DNS, backups, monitoring, and security review are completed. Do not deploy paid resources without reviewing and approving the current AWS estimate.

Review [`deploy/aws/COST_ESTIMATE.md`](deploy/aws/COST_ESTIMATE.md) before provisioning paid AWS resources.

### Prerequisites
- AWS CLI v2 authenticated (`aws sts get-caller-identity`)
- Docker CLI logged in to Amazon ECR
- Strong generated values for `DBPassword` (min 16 chars) and `AppSecretKey` (min 32 chars)

### Step-by-Step Provisioning
1. **Create ECR repository & push container image**:
   ```bash
   aws ecr create-repository --repository-name eems-prod --region us-east-1
   aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com
   docker build -t <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/eems-prod:latest .
   docker push <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/eems-prod:latest
   ```
2. **Deploy AWS CloudFormation stack** (`deploy/aws/cloudformation-eems.yaml`):
   ```bash
   aws cloudformation deploy \
     --stack-name eems-prod-stack \
     --template-file deploy/aws/cloudformation-eems.yaml \
     --capabilities CAPABILITY_IAM \
     --parameter-overrides \
       EnvironmentName=prod \
       ImageUri=<ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/eems-prod:latest \
       DBPassword=<STRONG_DB_PASSWORD> \
       AppSecretKey=<STRONG_JWT_SECRET>
   ```
3. **Run Alembic migrations as a one-off ECS Fargate task** (using the deployed cluster, subnets, and `ApiTaskDefinition` overriding command to `["alembic", "upgrade", "head"]`).
4. **Verify health and Swagger UI** using the `LoadBalancerDNS` output from CloudFormation.

## 5. GitHub Actions CI/CD Secrets & Variables

Configure in **GitHub Repository Settings → Secrets and variables → Actions**:
- Secret: `AWS_DEPLOY_ROLE_ARN` (IAM Role trusted by GitHub OIDC)
- Variables: `AWS_DEPLOY_ENABLED=true`, `AWS_REGION=us-east-1`, `ECR_REPOSITORY=eems-prod`, `ECS_CLUSTER=eems-prod-cluster`, `ECS_API_SERVICE=eems-prod-api`, `ECS_WORKER_SERVICE=eems-prod-worker`, `APP_BASE_URL=http://<alb-dns>`

# EEMS Deployment Guide

## 1. Local Docker Compose Deployment

1. Copy `.env.example` to `.env` (optional; `docker-compose.yml` defaults work out-of-the-box for local dev):
   ```bash
   cp .env.example .env
   ```
2. Build and start all services (`postgres`, `redis`, `migrate`, `api`, `celery-worker`, `celery-beat`):
   ```bash
   docker compose up -d --build
   ```
3. Verify health and API docs:
   - Health: `curl http://localhost:8000/api/v1/health`
   - Swagger UI: `http://localhost:8000/docs`
   - ReDoc: `http://localhost:8000/redoc`

## 2. Production AWS Deployment (ECS Fargate + RDS + ElastiCache)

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

## 3. GitHub Actions CI/CD Secrets & Variables

Configure in **GitHub Repository Settings → Secrets and variables → Actions**:
- Secret: `AWS_DEPLOY_ROLE_ARN` (IAM Role trusted by GitHub OIDC)
- Variables: `AWS_DEPLOY_ENABLED=true`, `AWS_REGION=us-east-1`, `ECR_REPOSITORY=eems-prod`, `ECS_CLUSTER=eems-prod-cluster`, `ECS_API_SERVICE=eems-prod-api`, `ECS_WORKER_SERVICE=eems-prod-worker`, `APP_BASE_URL=http://<alb-dns>`

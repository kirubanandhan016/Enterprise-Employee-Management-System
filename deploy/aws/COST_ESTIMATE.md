# AWS Deployment Cost Estimate (Cost-Conscious Architecture)

Region reference: `us-east-1` (N. Virginia), single-AZ non-NAT-Gateway VPC layout (saves ~$32/month by avoiding NAT Gateways while keeping RDS and ElastiCache private inside VPC security groups).

| AWS Resource | Configuration | Est. Monthly Cost (USD) | Notes |
|---|---|---:|---|
| **Amazon ECS Fargate (API)** | 0.25 vCPU, 0.5 GB RAM, 1 task (24x7) | ~$9.00 | Scales horizontally as needed |
| **Amazon ECS Fargate (Celery Worker)** | 0.25 vCPU, 0.5 GB RAM, 1 task (24x7) | ~$9.00 | Handles async email/payroll/reminders |
| **Application Load Balancer (ALB)** | 1 ALB + minimal LCU | ~$18.00 | Health checks + HTTP/HTTPS routing |
| **Amazon RDS PostgreSQL** | `db.t4g.micro`, Single-AZ, 20 GB gp3 | ~$13.00 | Eligible for 12-month Free Tier if account qualifies |
| **Amazon ElastiCache Redis** | `cache.t4g.micro`, 1 node | ~$12.00 | Eligible for 12-month Free Tier if account qualifies |
| **Amazon ECR** | < 1 GB Docker image storage | ~$0.10 | First 500 MB free/month |
| **AWS Secrets Manager** | 1 secret | ~$0.40 | Stores DB URL & JWT `SECRET_KEY` |
| **CloudWatch Logs** | 14-day retention (< 2 GB/mo) | ~$1.00 | Structured JSON logs |
| **Estimated Total (On-Demand)** | | **~$62.50 / month** | (~$37/month if RDS & ElastiCache qualify for Free Tier) |

## Cost-Saving Alternatives
1. **Single-EC2 / Lightsail Docker Compose** (`t4g.small` 2 GB RAM): **~$12–$15/month** total running API + PostgreSQL + Redis + Celery on one instance (best for portfolio/demo).
2. **AWS App Runner + Neon/Supabase Free PostgreSQL + Upstash Free Redis**: **~$5–$10/month**.

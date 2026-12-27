# AWS Deployment Architecture — DisasterMind

## Recommended AWS Services
- **Compute**: Amazon ECS (Fargate) running `backend` (FastAPI/Uvicorn) and `worker` (Celery) containers from ECR.
- **Frontend**: Amazon S3 + CloudFront (static Vite build) or Nginx container behind ALB.
- **Database**: Amazon RDS for PostgreSQL 16 with **PostGIS** extension enabled, Multi-AZ for high availability, automated daily snapshots + point-in-time recovery.
- **Cache & Broker**: Amazon ElastiCache for Redis (TLS enabled).
- **Object Storage**: Amazon S3 (versioned bucket) replacing local MinIO for rasters, GeoTIFFs, and MLflow artifacts.
- **Secrets**: AWS Secrets Manager injecting `JWT_SECRET_KEY`, `DATABASE_URL`, and `LLM_API_KEY` into ECS task definitions.
- **Observability**: CloudWatch Logs (structured JSON) + ALB healthchecks on `/health`.

## Pre-Deployment Checklist
1. Set `APP_ENV=production`, `DEBUG=false`, and a 256-bit `JWT_SECRET_KEY`.
2. Restrict `CORS_ORIGINS` to the production CloudFront/ALB domain.
3. Run `alembic upgrade head` as a one-off ECS migration task before rolling out new backend tasks.

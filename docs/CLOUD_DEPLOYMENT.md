# Cloud Deployment, Backup & Rollback Guide

> **Authorization Notice:** Do not deploy paid resources, purchase domains, or publish to Google Play without the project owner's explicit approval.

## Recommended Low-Cost Blueprints Included

1. **Render Blueprint (`deployment/render.yaml`):** Managed PostgreSQL + FastAPI API container + Background Worker container + Static Landing Website + Static Admin Dashboard (default `.onrender.com` HTTPS URLs — no domain purchase required).
2. **Railway (`deployment/railway.toml`):** Dockerfile-based API + PostgreSQL + Worker.
3. **Fly.io (`deployment/fly.toml`):** Region `bom` (Mumbai) for low latency to Indian users.
4. **Self-hosted VPS (`docker-compose.yml` + `deployment/nginx.conf`):** Single small Linux VM running PostgreSQL 16, Redis 7, API, Worker, Admin, and Website behind HTTPS reverse proxy (e.g., Caddy or Certbot).

## Pre-Deployment Checklist

1. Generate strong secrets:
   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(32))"
   ```
2. Set `APP_ENV=production`, `APP_DEBUG=false`, `ALLOW_PRIVATE_NETWORK_FETCH=false`, `SECRET_KEY`, `ADMIN_API_KEY`, `DATABASE_URL`, `ALLOWED_ORIGINS`.
3. Optional: Configure `AI_PROVIDER` (`gemini`, `openai_compatible`, or `ollama`) + `AI_API_KEY`. Leaving `AI_PROVIDER=disabled` keeps deterministic summaries active at `$0` cost.
4. Optional: Configure Firebase Cloud Messaging HTTP v1 (`FCM_ENABLED=true`, `FCM_PROJECT_ID`, `FCM_SERVICE_ACCOUNT_JSON_PATH`).

## Database Backup & Restoration

- **Backup:**
  ```bash
  DATABASE_URL="postgresql://..." ./scripts/backup_postgres.sh ./backups
  ```
  Schedule daily via cron (`0 2 * * *`) and store encrypted backups off-server.
- **Restore:**
  ```bash
  DATABASE_URL="postgresql://..." ./scripts/restore_postgres.sh ./backups/snt_backup_YYYYMMDDTHHMMSSZ.sql.gz
  ```

## Rollback Procedure

1. Roll back API & Worker container images to the previous verified Git SHA tag / release in your hosting provider dashboard.
2. If a database migration must be reverted:
   ```bash
   cd backend
   alembic downgrade -1
   ```
3. Verify `GET /health`, `GET /ready`, and `GET /api/v1/status`.
4. If data corruption occurred, restore the most recent verified backup into a fresh database, validate row counts, then swap `DATABASE_URL`.

# Smart Notice Tracker

**Never miss an important notice. Understand it in your own language. Know what to do next.**

Smart Notice Tracker is an independent, accessible, multilingual (**हिंदी**, **English**, **भोजपुरी**) public notice monitoring assistant designed for students, job aspirants, parents, rural/semi-urban citizens, elderly users, scholarship applicants, and business owners.

> **Disclaimer:** Smart Notice Tracker is an independent public utility. It is **not affiliated with, authorized by, or endorsed by any government agency or department**. Always verify final deadlines, fees, and eligibility on the official notice link provided with every update.

## Monorepo Structure

```text
smart-notice-tracker/
├── mobile/              # Flutter + Dart (Material 3, Riverpod, GoRouter, HI/EN/BHO, TTS/STT, SQLite cache, FCM)
├── backend/             # FastAPI + SQLAlchemy 2.0 + Alembic (22 tables) + Monitoring Engine + PDF/OCR + AI/Fallback + FCM
├── admin/               # Separate React + Vite + TypeScript Operations Dashboard (X-Admin-Key protected)
├── website/             # Public Landing Website (responsive, live status & sources, feedback form, /share/:code handler)
├── deployment/          # render.yaml, railway.toml, fly.toml, nginx.conf
├── scripts/             # dev_setup.sh, run_pilot_test.py, build_android.sh, backup_postgres.sh, restore_postgres.sh
├── docs/                # Architecture, API, Setup, Deployment, Costs, Privacy/Terms, Launch Checklist, Final Report
├── .github/workflows/   # backend-ci.yml, web-ci.yml, flutter-android-ci.yml (APK + AAB)
├── docker-compose.yml   # PostgreSQL 16 + Redis 7 + API + Worker + Admin + Website
└── .env.example         # Documented environment variables (zero committed secrets)
```

## Quick Start

### Option 1: Docker Compose (Recommended for full stack)
```bash
cp .env.example .env
# Edit SECRET_KEY and ADMIN_API_KEY inside .env
docker compose up --build
```
- API & OpenAPI Docs: `http://localhost:8000/docs`
- Admin Dashboard: `http://localhost:5173`
- Public Website: `http://localhost:5174`

### Option 2: Local Backend + Web (no Docker required)
```bash
# Backend
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
DATABASE_URL=sqlite+pysqlite:///./smart_notice_tracker.db .venv/bin/alembic upgrade head
DATABASE_URL=sqlite+pysqlite:///./smart_notice_tracker.db .venv/bin/uvicorn app.main:app --reload

# Monitoring Worker (in a second terminal)
DATABASE_URL=sqlite+pysqlite:///./smart_notice_tracker.db .venv/bin/python -m app.workers.runner --interval 60

# Run tests
.venv/bin/pytest -v

# Admin Dashboard
cd admin && npm ci && npm run dev

# Public Website
cd website && npm ci && npm run dev
```

### Option 3: Flutter Mobile App
See [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md) for Flutter/Android SDK instructions, or trigger `.github/workflows/flutter-android-ci.yml` on GitHub to build release `.apk` and `.aab` artifacts.

## Documentation Index

- [Architecture & Scalability](docs/ARCHITECTURE.md)
- [REST API Guide](docs/API_GUIDE.md)
- [Local Setup Guide](docs/LOCAL_SETUP.md)
- [Cloud Deployment, Backup & Rollback](docs/CLOUD_DEPLOYMENT.md)
- [Environment Variable Reference](docs/ENV_REFERENCE.md)
- [Estimated Monthly Operating Costs](docs/COST_ESTIMATES.md)
- [Public Launch Checklist](docs/PUBLIC_LAUNCH_CHECKLIST.md)
- [Privacy Policy (Draft)](docs/PRIVACY_POLICY_DRAFT.md)
- [Terms of Use (Draft)](docs/TERMS_OF_USE_DRAFT.md)
- [Known Limitations](docs/KNOWN_LIMITATIONS.md)
- [Final Project Report](docs/FINAL_PROJECT_REPORT.md)

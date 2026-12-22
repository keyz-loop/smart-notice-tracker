# Environment Variable Reference

Copy `.env.example` to `.env` for local usage. Never commit `.env` or real keys to Git.

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `APP_ENV` | No | `development` | `development` or `production` |
| `APP_DEBUG` | No | `false` | Verbose errors only in dev |
| `PUBLIC_BASE_URL` | Yes (prod) | `http://localhost:8000` | Public API URL |
| `WEBSITE_BASE_URL` | Yes (prod) | `http://localhost:5174` | Public site URL (used in tracker share links & QR) |
| `ALLOWED_ORIGINS` | Yes (prod) | localhost origins | Comma-separated CORS allowlist |
| `SECRET_KEY` | **Yes (prod)** | dev placeholder | HMAC key for hashing install tokens & recovery codes |
| `ADMIN_API_KEY` | **Yes (prod)** | dev placeholder | Required in `X-Admin-Key` header for `/admin/*` |
| `DATABASE_URL` | **Yes** | SQLite file | PostgreSQL (`postgresql+psycopg://...`) or SQLite |
| `REDIS_URL` | Optional | `redis://localhost:6379/0` | Used when `WORKER_MODE=redis_worker` |
| `WORKER_MODE` | No | `local_scheduler` | `local_scheduler` or `redis_worker` |
| `ALLOW_PRIVATE_NETWORK_FETCH` | No | `false` | Keep `false` in production (SSRF guard) |
| `RESPECT_ROBOTS_TXT` | No | `true` | Respect target website `robots.txt` |
| `ENABLE_PLAYWRIGHT_RENDERING` | No | `false` | Enable headless Chromium rendering for JS-heavy pages when permitted |
| `ENABLE_OCR` | No | `true` | Tesseract OCR fallback for scanned PDFs |
| `OCR_LANGUAGES` | No | `eng+hin` | Installed Tesseract language packs |
| `AI_PROVIDER` | No | `disabled` | `disabled`, `gemini`, `openai_compatible`, or `ollama` |
| `AI_MODEL` | No | `gemini-2.0-flash` | Model name for chosen AI provider |
| `AI_API_KEY` | If AI on | empty | Secret API key (never committed) |
| `AI_MONTHLY_BUDGET_USD` | No | `10.0` | Operator budget target |
| `FCM_ENABLED` | No | `false` | Enable Firebase Cloud Messaging HTTP v1 push |
| `FCM_PROJECT_ID` | If FCM on | empty | Firebase project ID |
| `FCM_SERVICE_ACCOUNT_JSON_PATH` | If FCM on | empty | Path to mounted service account JSON |
| `VITE_API_BASE_URL` | Web build | `http://localhost:8000/api/v1` | Backend API base URL for `admin/` and `website/` |
| `VITE_ANDROID_APK_URL` | Web build | empty | Optional direct APK download link on landing website |

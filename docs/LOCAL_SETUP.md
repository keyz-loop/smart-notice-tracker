# Local Setup Guide

## Prerequisites

- **Backend & Scripts:** Python 3.12+ (recommended: `uv`), optional Tesseract OCR (`eng` + `hin` packs) for scanned PDFs.
- **Admin Dashboard & Public Website:** Node.js 20+ / 22+ and npm.
- **Mobile App (Android/iOS):** Flutter SDK 3.24+ / 3.27+, Android SDK (`ANDROID_HOME`), JDK 17+.
- **Full Stack Containerized:** Docker & Docker Compose.

## Step-by-step Local Backend (SQLite, fastest)

```bash
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"

export DATABASE_URL="sqlite+pysqlite:///./smart_notice_tracker.db"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Run the monitoring worker in a separate terminal:
```bash
cd backend
export DATABASE_URL="sqlite+pysqlite:///./smart_notice_tracker.db"
.venv/bin/python -m app.workers.runner --interval 60
```

Run tests & real public-site pilot:
```bash
cd backend && .venv/bin/pytest -v
cd .. && backend/.venv/bin/python scripts/run_pilot_test.py
```

## Admin Dashboard & Public Website

```bash
cd admin && npm install && npm run dev    # http://localhost:5173
cd website && npm install && npm run dev  # http://localhost:5174
```

## Flutter Mobile App

1. Install Flutter SDK and Android Studio / Android Command-line Tools.
2. Run `flutter doctor` to confirm Android toolchain.
3. Optional Firebase push setup: place your Firebase project's `google-services.json` in `mobile/android/app/` (the app still runs cleanly with in-app inbox fallback without it).
4. Run on an Android emulator (`10.0.2.2` connects to host `localhost:8000`):
   ```bash
   cd mobile
   flutter pub get
   flutter analyze
   flutter test
   flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1
   ```
5. To compile release APK + Google Play AAB:
   ```bash
   API_BASE_URL=https://YOUR_DEPLOYED_API/api/v1 ./scripts/build_android.sh
   ```

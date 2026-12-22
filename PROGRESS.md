# Smart Notice Tracker — Project Progress

Last updated: 2026-12-22

## Status Legend
- `[x]` Completed & verified locally
- `[~]` Implemented (requires external SDK/service to compile/run live)
- `[!]` Blocked / Requires owner credentials or approval

## Phase Checklist
- [x] Phase 1: Environment inspection & live URL verification (15 verified HTTP 200 sources; `upsc.gov.in` excluded due to HTTP 403)
- [x] Phase 2: Monorepo architecture, 22 SQLAlchemy models, Alembic migration (`105204706aeb_initial_schema.py`), API foundation
- [x] Phase 3: Core vertical slice (anonymous install, trackers, shared monitoring engine, baseline/diffing, notifications, retry/error state separation)
- [x] Phase 4: PDF/OCR pipeline, grounded fact extractor, provider-independent AI + deterministic fallback, HI/EN/BHO localization, voice intent, smart matching
- [x] Phase 5: Calendar & `.ics` reminders, grounded Q&A, QR/share, offline cache, recovery codes, Admin Dashboard (`admin/`), Public Landing Website (`website/`)
- [x] Phase 6: Backend pytest (11/11 passed), Ruff lint clean, Alembic upgrade verified, real 4-site pilot test passed, OpenAPI exported (46 paths), Admin & Website production builds passed
- [~] Phase 6b: Flutter mobile app (`mobile/`) complete with all 25 screens & tests — requires Flutter/Android SDK or GitHub Actions CI to run `flutter test` & compile `.apk`/`.aab`
- [x] Phase 7: Docker Compose, Dockerfiles, Render/Railway/Fly/Nginx configs, GitHub Actions CI (incl. Android APK/AAB workflow), backup/restore/build scripts
- [x] Phase 8: Full documentation suite (11 docs in `docs/` + `README.md` + `FINAL_PROJECT_REPORT.md`)

## Externally Dependent / Owner Action Items
- `[!]` Install Flutter SDK + Android SDK locally (or push to GitHub & run `.github/workflows/flutter-android-ci.yml`) to generate `.apk` / `.aab`.
- `[!]` Authorize cloud hosting provider (Render / Railway / Fly.io / VPS) and set production `SECRET_KEY` and `ADMIN_API_KEY`.
- `[!]` Supply Firebase project (`google-services.json`, `FCM_PROJECT_ID`, service account JSON) for real FCM push notifications.
- `[!]` Optional: Supply `AI_API_KEY` if hosted LLM summaries are desired (`AI_PROVIDER=disabled` fallback works at $0).
- `[!]` Explicit owner approval required before purchasing domains, enabling paid billing, or publishing to Google Play.

# Public Launch Checklist

## Technical Readiness
- [x] Monorepo cleanly structured (`mobile/`, `backend/`, `admin/`, `website/`, `deployment/`, `scripts/`, `docs/`).
- [x] Backend pytest suite passing (11/11 tests).
- [x] Alembic migration generated and verified (`105204706aeb_initial_schema.py`).
- [x] Real public-site pilot tested against 4 official portals (RBI RSS, BPSC Bihar, NTA, ISRO).
- [x] Admin Dashboard and Public Landing Website TypeScript + Vite production builds.
- [ ] Run `flutter pub get`, `flutter analyze`, `flutter test` on a machine/CI with Flutter SDK.
- [ ] Compile release `.apk` and `.aab` via `.github/workflows/flutter-android-ci.yml` or `scripts/build_android.sh`.
- [ ] Run staging load test against PostgreSQL + Redis before advertising user-capacity numbers.

## External Accounts & Owner Approvals Required
- [ ] Cloud hosting account authorized (Render / Railway / Fly.io / VPS) + deploy PostgreSQL, API, Worker, Website, Admin.
- [ ] Configure strong production `SECRET_KEY` and `ADMIN_API_KEY`.
- [ ] Create Firebase project, add `google-services.json` to `mobile/android/app/`, configure `FCM_PROJECT_ID` and service account JSON.
- [ ] Optional: Provision `AI_API_KEY` (or leave `AI_PROVIDER=disabled` for zero-cost fallback).
- [ ] Review & legally finalize Privacy Policy and Terms of Use drafts.
- [ ] Capture real device screenshots from the compiled Android app for website & store listing.
- [ ] Generate release signing keystore (`key.properties`) and store safely outside Git.
- [ ] Explicit owner approval before enabling paid billing, purchasing a custom domain, or publishing to Google Play.

## Release Verification (After Live Deployment)
- [ ] Verify `GET https://<api>/health`, `/ready`, `/api/v1/status`.
- [ ] Run end-to-end check on deployed backend: register anonymous install -> add tracker -> baseline -> detect update -> verify inbox/push.
- [ ] Test database backup script & confirm restore into a scratch DB.
- [ ] Verify rollback procedure documented in `docs/CLOUD_DEPLOYMENT.md`.

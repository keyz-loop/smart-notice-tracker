# Known Limitations

1. **Host Tooling Gaps During Build:** This development environment did not have Flutter SDK, Dart SDK, Android SDK, Docker, PostgreSQL server, Redis server, Tesseract OCR binary, or Playwright installed. Therefore:
   - The Flutter mobile app (`mobile/`) is fully written with tests and Android/iOS project configuration, but **`flutter analyze`, `flutter test`, and local `.apk`/`.aab` compilation have NOT been executed locally yet**. Use GitHub Actions (`.github/workflows/flutter-android-ci.yml`) or install Flutter + Android SDK locally to build and verify.
   - Docker image builds and live PostgreSQL/Redis integration have NOT been run on this host (Alembic migrations and SQLAlchemy models were verified on SQLite and designed for PostgreSQL 16 compatibility).
2. **Bot-Protected / JS-Heavy Official Portals:** During live verification on 2026-12-22:
   - `https://upsc.gov.in/whats-new` and `https://www.education.gov.in/` returned `HTTP 403` to automated HTTP requests; `https://www.ibps.in/`, `https://pib.gov.in/`, `https://www.aicte-india.org/` timed out/failed. Unverified sources are intentionally excluded from the public catalog.
   - Enable `ENABLE_PLAYWRIGHT_RENDERING=true` only when legally permitted and Chromium is installed.
3. **Scanned PDF OCR:** In `backend/Dockerfile`, `tesseract-ocr-eng` and `tesseract-ocr-hin` are installed automatically. When running outside Docker without Tesseract installed, scanned image-only PDFs accurately return `extraction_method="failed"` with an uncertainty flag instead of fabricating text.
4. **Live Push Delivery & Paid AI:** Firebase Cloud Messaging (`FCM_ENABLED=false`) and hosted AI (`AI_PROVIDER=disabled`) require owner credentials. In-app inbox fallback and deterministic extractive summaries/Q&A work out of the box.
5. **Not Yet Load-Tested:** Capacity figures in `docs/ARCHITECTURE.md` and costs in `docs/COST_ESTIMATES.md` are planning assumptions until staging load tests are executed.
6. **Live Cloud Deployment:** No cloud credentials or approval to enable paid services were provided, so nothing has been deployed to a live public URL or published to Google Play.

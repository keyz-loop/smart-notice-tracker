# REST API Guide

When the FastAPI backend is running, full interactive OpenAPI documentation is available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

## Authentication Headers

- **Anonymous Mobile Users:** `X-Install-Token: snt_...` (returned once by `POST /api/v1/installations/register` or `POST /api/v1/installations/recover`). No login, phone, email, or password required.
- **Admin Dashboard (Private):** `X-Admin-Key: <ADMIN_API_KEY>` (never embedded in the mobile app or website).

## Endpoints Summary (`/api/v1`)

| Group | Method & Path | Description |
| --- | --- | --- |
| Health | `GET /health`, `GET /ready`, `GET /api/v1/status` | Liveness, DB readiness, public service status & announcements |
| Installations | `POST /installations/register` | Create anonymous installation |
| Preferences | `GET/PATCH /installations/preferences` | Language, accessibility, notification, offline, matching profile |
| Recovery | `POST /installations/recovery-code`, `POST /installations/recover` | One-time recovery code generation & token rotation |
| Portability | `GET /installations/backup`, `DELETE /installations/me` | Export JSON backup / delete all user data permanently |
| Sources | `GET /sources/categories`, `GET /sources/catalog`, `POST /sources/preview` | Search verified sources, preview & validate arbitrary public URL |
| Trackers | `GET/POST /trackers`, `GET/PATCH/DELETE /trackers/{id}` | Full tracker CRUD (soft delete) |
| Tracker Actions | `POST /trackers/{id}/{pause,resume,check-now,restore}` | Pause, resume, immediate check, undo delete |
| Sharing | `GET /trackers/{id}/share`, `GET /trackers/shared/{share_code}` | Public share link + base64 PNG QR code (no private IDs) |
| Notices | `GET /notices`, `GET /notices/{id}`, `GET /notices/{id}/versions` | Smart-matched paginated inbox, detail, version diff history |
| Documents | `GET /notices/documents/{document_id}/download` | Download cached public PDF |
| Bookmarks | `POST/DELETE /notices/{id}/save` | Save/remove notice for offline reading |
| AI & Voice | `POST /ai/voice/parse`, `POST /ai/notices/{id}/summary`, `POST /ai/notices/{id}/ask` | Voice intent extraction, cached multilingual summary, grounded Q&A |
| Reminders | `GET/POST /reminders`, `PATCH/DELETE /reminders/{id}`, `GET /reminders/{id}/ics` | Deadline calendar reminders + iCalendar `.ics` export |
| Notifications | `POST /notifications/token`, `GET /notifications/inbox`, `POST /notifications/{id}/read`, `POST /notifications/read-all` | FCM token registration + in-app inbox fallback |
| Feedback | `POST /feedback` | General feedback, broken source reports, summary corrections |
| Admin | `GET /admin/overview`, `GET/POST/PATCH /admin/sources`, `POST /admin/sources/{id}/check-now`, `GET /admin/jobs`, `GET/PATCH /admin/feedback`, `POST /admin/announcements`, `GET /admin/audit` | Protected operations dashboard endpoints |

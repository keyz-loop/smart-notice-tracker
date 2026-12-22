# Architecture & Scalability

```mermaid
flowchart LR
  Mobile["Flutter Mobile App\n(HI / EN / BHO, TTS/STT, SQLite Cache)"]
  Website["Public Landing Website\n(React + Vite)"]
  Admin["Admin Dashboard\n(React + Vite, X-Admin-Key)"]
  API["FastAPI Backend\n(/api/v1 REST + OpenAPI)"]
  DB[("PostgreSQL 16\n(22 Normalized Tables)")]
  Redis[("Redis 7\n(Job Queue)")]
  Worker["Monitoring Worker\n(Shared-Source Polling)"]
  Fetcher["HTTP / RSS / JSON / PDF\n+ Tesseract OCR / Optional Playwright"]
  AI["Provider-Independent AI Layer\n(Gemini / OpenAI-compatible / Ollama\n+ Deterministic Fallback)"]
  FCM["Firebase Cloud Messaging\n+ In-App Inbox Fallback"]

  Mobile --> API
  Website --> API
  Admin --> API
  API --> DB
  API --> Redis
  Worker --> Redis
  Worker --> DB
  Worker --> Fetcher
  Worker --> AI
  Worker --> FCM
```

## Key Architectural Decisions

1. **Shared-Source Monitoring:** Multiple anonymous installations tracking the same URL share one `public_sources` row, one `source_snapshots` sequence, and one monitoring job. Detected changes fan out via `tracker_subscriptions` to deduplicated `notification_events`.
2. **Baseline-First Anti-Spam:** The first successful check establishes a baseline snapshot (`is_baseline_item=True`) without firing notification floods for pre-existing notices.
3. **Strict Status Separation:** Failed fetches, timeouts, HTTP 403 blocks, extraction errors, and robots.txt disallowances NEVER report `"no_new_notices"`. Trackers accurately surface `check_failed` (`वेबसाइट चेक नहीं हो सकी`) or `retrying` (`दोबारा कोशिश होगी`) with exponential retry delays.
4. **Provider-Independent AI + Non-AI Fallback:** AI summaries are cached by `(notice_id, content_hash, language)`. Unchanged notices never re-invoke an LLM. If `AI_PROVIDER=disabled` or an AI call fails, deterministic extractive summaries and grounded Q&A keep working at `$0` cost and never block notifications.
5. **Security & SSRF Protection:** All public URL fetches validate scheme (`http`/`https`), disallow embedded credentials, resolve DNS, block loopback/private/link-local/reserved IPs (while unwrapping RFC 6052 NAT64 `64:ff9b::/96` embedded public IPv4 on IPv6-only networks), and respect `robots.txt`. Admin endpoints require constant-time verified `X-Admin-Key`.
6. **Database Compatibility:** SQLAlchemy 2.0 declarative schema + Alembic migrations (`105204706aeb_initial_schema.py`) work cleanly on PostgreSQL 16 (production) and SQLite (fast local dev/tests).

## Capacity Assumptions (Not Yet Load-Tested)

> No production load test has been executed yet. Figures below are architectural planning assumptions only:

- Shared monitoring scales primarily with **unique sources**, not total users.
- With 100 unique sources polled every 2 hours (~0.83 requests/minute), a single worker process with `WORKER_CONCURRENCY=4` uses minimal CPU/RAM.
- Before claiming support for thousands of concurrent users, run `locust` / `k6` against a staging PostgreSQL + Redis deployment.

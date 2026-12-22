# Estimated Monthly Operating Costs (Illustrative)

> These are **illustrative planning estimates** based on typical low-cost open-source/cloud tiers. Actual pricing varies by provider, region, and usage. **No production load test has been executed yet.**

| Tier | Workload Assumption | Hosting + DB + Worker | AI Summaries (cached) | FCM Push | Total / Month |
| --- | --- | --- | --- | --- | --- |
| **Pilot (Free/Minimal)** | 15–30 unique sources, ~50–200 users, `AI_PROVIDER=disabled` | $0 – $5 (free static sites + starter VM/PaaS) | $0 (deterministic fallback) | $0 | **$0 – $5** |
| **Small Public Launch** | ~100 unique sources, ~1,000 users, ~500 new notices/mo | ~$12 – $25 (API + Worker + managed Postgres) | ~$0.50 – $2 (cached Gemini/low-cost LLM) | $0 | **~$13 – $27** |
| **Growing** | ~500 unique sources, ~10,000 users | ~$40 – $85 (scaled Postgres + Redis + workers) | ~$3 – $12 | $0 | **~$43 – $97** |

## Cost Optimization Controls Already Built In

- Shared source monitoring across all users tracking the same URL.
- HTTP `ETag` / `Last-Modified` conditional requests (304 Not Modified skips re-parsing).
- Content-hash caching of AI summaries in `ai_summaries` table (unchanged notices never re-call LLM).
- Non-AI deterministic fallback summaries & grounded Q&A at `$0` cost.
- Optional Google Play Developer fee ($25 one-time) is **not** paid or activated automatically — requires owner approval.

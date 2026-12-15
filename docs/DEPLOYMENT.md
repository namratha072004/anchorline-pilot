# Deployment

| Piece | Where | State |
|---|---|---|
| Repo | https://github.com/namratha072004/anchorline-pilot (private) | live |
| Database | Neon project `anchorline-pilot`, region aws-us-east-1, pooled connection string | live, migrated |
| Worker | GitHub Actions `.github/workflows/pilot.yml` (cron, UTC) | live; needs `GEMINI_API_KEY_1` and Gmail secrets to do everything |
| Dashboard | Vercel project `anchorline-pilot`, root directory `web`, linked to the repo (push = deploy) | needs `DATABASE_URL` env var set by the owner, then a redeploy |
| CI evals | `.github/workflows/evals.yml` on every push | live |

## Secret NAMES (values only in `.env`, GitHub Actions secrets, Vercel env vars)
- **GitHub Actions secrets:** `ALPACA_KEY_ID`, `ALPACA_SECRET_KEY`, `GEMINI_API_KEY_1`, `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3`, `DATABASE_URL`, `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, `SEC_USER_AGENT`. (Alpaca, DATABASE_URL, SEC_USER_AGENT already set from the local `.env`; the rest were blank.)
- **Vercel env vars:** `DATABASE_URL` only (server-side; the browser never sees it).
- Pooled `DATABASE_URL`: Neon console → project `anchorline-pilot` → Connect → enable "Connection pooling" (host contains `-pooler`).
- The local `.env` accepts either `GEMINI_API_KEY_1..3` or a single `GEMINI_API_KEY`.

## Schedules (UTC; US EST in December)
13:07 collect · 13:37 report (7:07 pm IST) + backup slot 14:07 · 14:37 to 20:37 about every 30 min trade · 20:47 close · 21:23 learn. Mon-Fri. Minutes are off the :00/:30 peaks because GitHub dropped every scheduled run on 14 Dec (none fired in ~4 hours of market time), so schedule reliability is a known risk: if a run is missing, trigger it from Actions → pilot → Run workflow. Jobs exit cleanly on market holidays (Alpaca clock) and are idempotent (`client_order_id`, unique event decisions, one report per day).

## Free-tier limits found (from docs via web search; verify before relying)
- **Neon Free:** 100 CU-hours/project/month, 1 GB storage/project; writes fail (no overage billing) if storage is exceeded. Older pages show smaller numbers.
- **Vercel Hobby:** cron jobs once per day only (hence Actions for scheduling); function max duration ~300 s (not confirmed on the Hobby page).
- **GitHub Actions Free:** 2,000 minutes/month for private repos, jobs rounded up to whole minutes. Our load ≈ 18 runs/day x ~1-2 min ≈ 450-700 min/month. Scheduled workflows can start late (up to ~15 min at busy times); minimum cron interval is 5 minutes (not confirmed in the search, known from GitHub's docs). The code never assumes exact timing.
- **Gemini:** limits are per project not per key; exact free RPD not published as a fixed table. See [COST](COST.md). Unverified: assumed 250/day.
- **Gmail:** app passwords need 2-step verification; a school Google Workspace may block them (see RUNBOOK).

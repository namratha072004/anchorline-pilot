# Deployment

| Piece | Where | State |
|---|---|---|
| Repo | https://github.com/namratha072004/anchorline-pilot (private) | live |
| Database | Neon project `anchorline-pilot`, region aws-us-east-1, pooled connection string | live, migrated |
| Worker | GitHub Actions `.github/workflows/pilot.yml` (started by cron-job.org via workflow_dispatch; GitHub cron as backup) | live; needs `GEMINI_API_KEY_1` and Gmail secrets to do everything |
| Dashboard | Vercel project `anchorline-pilot`, root directory `web`, linked to the repo (push = deploy) | needs `DATABASE_URL` env var set by the owner, then a redeploy |
| CI evals | `.github/workflows/evals.yml` on every push | live |

## Secret NAMES (values only in `.env`, GitHub Actions secrets, Vercel env vars)
- **GitHub Actions secrets:** `ALPACA_KEY_ID`, `ALPACA_SECRET_KEY`, `GEMINI_API_KEY_1`, `GEMINI_API_KEY_2`, `GEMINI_API_KEY_3`, `DATABASE_URL`, `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, `SEC_USER_AGENT`. (Alpaca, DATABASE_URL, SEC_USER_AGENT already set from the local `.env`; the rest were blank.)
- **Vercel env vars:** `DATABASE_URL` only (server-side; the browser never sees it).
- Pooled `DATABASE_URL`: Neon console → project `anchorline-pilot` → Connect → enable "Connection pooling" (host contains `-pooler`).
- The local `.env` accepts either `GEMINI_API_KEY_1..3` or a single `GEMINI_API_KEY`.

## Schedules (UTC; US EST in December)
**Primary: cron-job.org -> GitHub `workflow_dispatch`.** The owner runs one timer per slot that calls `POST /repos/namratha072004/anchorline-pilot/actions/workflows/pilot.yml/dispatches` with `{"ref":"main","inputs":{"job":"report|trade|close|learn"}}` (token held only in the cron-job.org account; never in this repo). Mon-Fri: report 13:37 (7:07 pm IST) · trade 14:37, then 15:07 and 15:37 through 20:37 · close 20:47 · learn 23 min past 21. The `job` input is a fixed choice (report, trade, close, learn, plus the optional `inbox`); any other value fails the run.

**Optional fast inbox timer (owner adds it in cron-job.org; not added by me):** same URL and header, body `{"ref":"main","inputs":{"job":"inbox"}}`, every 10 minutes Mon-Fri 13:00-21:00 UTC at minutes :02/:12/:22/:32/:42/:52 (never :07/:37, those are trading slots). It only reads the inbox and applies/refuses change emails (and sends the short reply). Without it, change emails wait for the next trade run (up to 30 min) or the 13:37 report. It has its own concurrency group, so it never blocks or cancels a trading run. Cost: about 1 Actions minute per run.
**Backup: GitHub's own `schedule:` cron** (same slots, plus 13:07 collect and a 14:07 backup report). It did not fire at all on 14-15 Dec (0 scheduled runs), which is why cron-job.org is primary.
**Double triggers are harmless:** concurrency group `pilot-run` (never two at once), run-level duplicate guard (`run.py`: a same-kind run that finished OK within 20 min makes the second skip and say so), one report per date, `client_order_id`, one decision per event. Jobs exit cleanly on market holidays (Alpaca clock). If a slot is missed, start it by hand: Actions -> pilot -> Run workflow.

## Free-tier limits found (from docs via web search; verify before relying)
- **Neon Free:** 100 CU-hours/project/month, 1 GB storage/project; writes fail (no overage billing) if storage is exceeded. Older pages show smaller numbers.
- **Vercel Hobby:** cron jobs once per day only (hence Actions for scheduling); function max duration ~300 s (not confirmed on the Hobby page).
- **GitHub Actions Free:** 2,000 minutes/month for private repos, jobs rounded up to whole minutes. Our load ≈ 18 runs/day x ~1-2 min ≈ 450-700 min/month. Scheduled workflows can start late (up to ~15 min at busy times); minimum cron interval is 5 minutes (not confirmed in the search, known from GitHub's docs). The code never assumes exact timing.
- **Gemini:** limits are per project not per key; exact free RPD not published as a fixed table. See [COST](COST.md). Unverified: assumed 250/day.
- **Gmail:** app passwords need 2-step verification; a school Google Workspace may block them (see RUNBOOK).

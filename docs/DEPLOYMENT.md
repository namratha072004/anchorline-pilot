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
**Double triggers are harmless:** concurrency group `pilot-run` (never two at once), run-level duplicate guard (`run.py`: a same-kind run that finished OK within 4 min makes the second skip and say so), one report per date, `client_order_id`, one decision per event. Jobs exit cleanly on market holidays (Alpaca clock). If a slot is missed, start it by hand: Actions -> pilot -> Run workflow.

## Free-tier limits found (from docs via web search; verify before relying)
- **Neon Free:** 100 CU-hours/project/month, 1 GB storage/project; writes fail (no overage billing) if storage is exceeded. Older pages show smaller numbers.
- **Vercel Hobby:** cron jobs once per day only (hence Actions for scheduling); function max duration ~300 s (not confirmed on the Hobby page).
- **GitHub Actions Free:** 2,000 minutes/month for private repos, jobs rounded up to whole minutes. Our load ≈ 18 runs/day x ~1-2 min ≈ 450-700 min/month. Scheduled workflows can start late (up to ~15 min at busy times); minimum cron interval is 5 minutes (not confirmed in the search, known from GitHub's docs). The code never assumes exact timing.
- **Gemini:** limits are per project not per key; exact free RPD not published as a fixed table. See [COST](COST.md). Unverified: assumed 250/day.
- **Gmail:** app passwords need 2-step verification; a school Google Workspace may block them (see RUNBOOK).


## cron-job.org timers for 10-minute trading (UTC; method POST; same URL and Authorization header as the other jobs)
Body for trade jobs: `{"ref":"main","inputs":{"job":"trade"}}`. Remove the old 30-minute trade timers first (a double trigger is harmless but wasteful).
- `37,47,57 14 * * 1-5`
- `7,17,27,37,47,57 15-19 * * 1-5`
- `7,17,27,37,57 20 * * 1-5`   (no 20:47: that slot is the closing check)
Body for the inbox job: `{"ref":"main","inputs":{"job":"inbox"}}`
- `2,12,22,32,42,52 13-21 * * 1-5`   (recommended: working hours, Mon-Fri). All day every day would be `2,12,22,32,42,52 * * * *`.
Minutes never collide with report 13:37, close 20:47, learn 21:23 or the trade slots.

## GitHub Actions minutes
Measured wall time: a trading run 42-60 s (will grow a little with more judgements), an inbox-only run about 30 s, bookkeeping runs 12-20 s. Each job is billed rounded up to whole minutes: trade 1-2, inbox 1.
- Trade every 10 min 14:37-20:57 (38-39 runs): 39-78 min/day.
- Inbox all day every day (144 runs): 144 min/day; Mon-Fri 13:00-21:59 only (54 runs): 54 min/day.
- Report/close/learn: about 4 min/day. CI evals: about 1-2 min per push.
- Private repo on GitHub Free: 2,000 min/month, so "all-day inbox + 10-min trade" (about 190-230 min/day) would run out in about 9 days. The repo is PUBLIC since 16 Dec 2026, and standard GitHub-hosted runners are free without a minutes limit for public repositories, so this no longer binds.

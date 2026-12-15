# Runbook: debug in this order
1. **Recent changes:** `CHANGELOG.md`, `git log`, the last GitHub Actions run (Actions tab → pilot).
2. **AI layer:** dashboard `/karthik` → Daily AI cost and Run history; `ai_calls` rows with `ok=false` and `error`. No key = "AI unavailable: no Gemini API key is set". 429s = quota (limits are per project; keys 2/3 only help if in other projects). Wrong model = the live list lookup failed, check `gemini.FALLBACK_MODEL`.
3. **Database:** Neon console (project `anchorline-pilot`): compute hours/storage; `runs` table for failures. Pooled URL must contain `-pooler`.
4. **Hosting:** Vercel project → Deployments; `DATABASE_URL` env var present? Redeploy after setting it. GitHub Actions: secrets present? Runs are started by cron-job.org (workflow_dispatch): if none appear, check the cron-job.org job history and token expiry first; GitHub's own cron is a backup and has been unreliable.
5. **External APIs:** Alpaca paper status (`/v2/account`, `/v2/clock`); SEC needs `SEC_USER_AGENT` with name + email; PR Newswire/Fed RSS format changes show as "SOURCE ERROR" in run notes; GlobeNewswire is blocked (403).

## Common situations
- **Halt everything now:** email the system from squad_1 "pause trading", or insert into `rules` (key `trading_paused`, value `true`). Exits keep running. Resume with "resume trading".
- **Gmail login fails:** app passwords are blocked on some school Workspace accounts. Use a personal Gmail with 2-step verification + app password, put it in `GMAIL_ADDRESS`/`GMAIL_APP_PASSWORD` (`.env` and Actions secrets). Until then the report cannot send and the inbox is not read (both are recorded as errors, not hidden).
- **Dry run:** `cd worker && python -m anchorline.run dryrun --force` (no orders; decisions rolled back).
- **Manual run on GitHub:** Actions → pilot → Run workflow → job name.
- **Open position stuck:** the next `trade`/`close` run sells it when due; or sell it in the Alpaca paper dashboard and the next run reconciles the trade as closed.

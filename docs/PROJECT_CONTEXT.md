# Project context (read with CHANGELOG.md before any change)

## Status (14 Dec 2026, ~11 pm IST)
Built and pushed: worker pipeline, safety gate, rubric, exits, learner, inbox handler, report, Actions schedules, Neon schema, 3-page dashboard, evals, docs. Window: 14-18 Dec 2026; submission 16 Dec.

| Piece | State |
|---|---|
| Alpaca PAPER connection | verified: account ACTIVE, $100,000 cash (the account has 2x margin buying power; the code uses cash only) |
| News ingestion | verified live: Alpaca news, SEC 8-K Atom, PR Newswire RSS, Fed RSS |
| Dry run | ran end to end up to the AI call (158 items collected, 126 fresh single-stock events); stops there because no Gemini key |
| Gemini (AI judge) | **live**: key 1 works (model discovered live: `gemini-3.8-flash`), set as GitHub secret `GEMINI_API_KEY_1`. Keys 2 and 3 were rejected by Google as invalid (probably damaged when pasted) so only key 1 is used |
| Gmail (report + inbox) | **live**: IMAP and SMTP login verified for the school account with an app password; GitHub secrets `GMAIL_ADDRESS` / `GMAIL_APP_PASSWORD` set. Live inbox read worked (37 recent messages logged as ignored, bodies never fetched). A real squad_1 email has not been tested yet and no report has been sent yet; the first is scheduled 13:30 UTC 15 Dec |
| Vercel dashboard | project created and linked to the repo (root `web`); **`DATABASE_URL` env var must be added by the owner, then redeploy** |
| Real paper cycles | 2 real `trade` cycles ran on 14 Dec with the live AI: 12 events judged, all skipped (analyst ratings, bare 8-K headers, wrong-ticker matches). No order yet; the bar was not lowered |
| Evals | **57 passed, 0 failed** (22 safety + 35 pipeline/email), locally and in GitHub CI. They test the real code against a fake broker, a fake AI and a fake IMAP server; they do NOT prove the live Gemini, Gmail or order-fill paths |
| GitHub Actions | manual dry run succeeded in the cloud (secrets, Python 3.11, Neon, Alpaca, news all work); scheduled runs are active |
| Dashboard | **https://anchorline-pilot-zeta.vercel.app** (also anchorline-pilot-mesa-ai1.vercel.app). NOT `anchorline-pilot.vercel.app`: that name belongs to a different, unrelated app. As of 15 Dec 18:45 UTC this dashboard returns HTTP 500 because the Vercel project has NO env vars (`DATABASE_URL` missing), and Git-triggered deploys since ~16:00 UTC are "Blocked" (commit author has no linked Vercel Git account). Owner must add `DATABASE_URL` in Vercel, then deploy with `vercel --prod`. |

## Components map as built
Scheduler (GitHub Actions) → Market data (Alpaca) · Inbox (Gmail IMAP) → Memory (Neon) · News sources → Filter (code) → AI analyst (Gemini Flash) → Safety gate (code) → Alpaca paper → Learner → Reporter (email + dashboard). Matches `components_map.png`; every box exists in code. See ARCHITECTURE.md.

## Assumptions / open items ("Assumed" = the case is silent)
- Assumed score weights, buy threshold 7, size 5% at 7 scaling to 10% at 9+, stop -3%, take-profit +4%, hold 3 trading days, trust start values (SEC 0.9, press 0.8, newswire 0.6, other 0.4), trust step 20%, floor 0.2.
- Assumed drawdown halt 5%; cash reserve 1% of equity; max 12 open positions; min price $5; min 20-day average volume 500k (consolidated); max 6 AI judgements per run; slippage buffer 0.5%.
- Assumed 1/14 equal family shares ("Family 1" is the demo family).
- Assumed Gemini free-tier daily budget 250 requests (alert 70%, kill 100%). Real free-tier numbers could not be verified (Google no longer publishes a fixed table; limits are per project). Gemini model name is discovered live; fallback `gemini-3.7-flash` is unverified.
- Assumed email-changeable bounds: cap 1-25%, hold 1-10 days, threshold 5-10, stop 0.5-20%, take-profit 0.5-50%. A cap above 25% is refused and reported (spec example: above 100%). Karthik's "raise to 15%" is applied.
- Email auth is stricter than the spec: dkim/spf/dmarc pass must be aligned to `mesaschool.co`. If the school signs with another domain, legitimate mail would be refused loudly ("authentication failed or not aligned"). Not verified against a real squad_1 email.
- "UNSEEN" per spec, plus a 5-day search of mail FROM squad_1 (any seen state) so a mail the builder already opened is not missed; other senders' bodies are never fetched.
- Alpaca news items with several tickers or none are not traded (ambiguous). SEC 8-K events carry only the item type (no filing body: no scraping), so their surprise score is naturally low.
- Gemini keys from one Google project share one quota; failover to key 2/3 only helps across projects.
- Unverified: GitHub cron lateness, Vercel Hobby function duration, Neon limits (taken from docs search).
- Risk: 20 completed trades in a 5-day window with 3-day holds may be unreachable; the system will not lower its bar.
- Privacy decisions: the mailbox is a real person's inbox. Only the last 5 days are looked at; other senders are logged as headers, shown on the public dashboard as sender domain only (no subject), and in the report as a count only. Gaps: no sector data source (the AI states a sector; sector rules rely on it); the inbox handler was live-tested once on 15 Dec from the test sender (cap change applied) but not with real squad_1 mail; GlobeNewswire/Business Wire not usable.

## Keys (names only)
`ALPACA_KEY_ID`, `ALPACA_SECRET_KEY`, `ALPACA_TRADING_BASE_URL`, `ALPACA_DATA_BASE_URL`, `GEMINI_API_KEY_1/2/3` (or `GEMINI_API_KEY`), `DATABASE_URL`, `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD`, `SEC_USER_AGENT`.

## company.md / icp.md
Not applicable (internal tool).

## Known gap
- `report_detail` (short|detailed) is accepted by the email whitelist and stored, but `report.py` does not read it yet, so changing it has no visible effect. Use `position_max_pct` for a visible end-to-end email test.

## Testing mode: ENDED 16 Dec 2026
- Switched to the real setup on the owner's instruction ("switch now"): `TEST_SENDER_ADDRESS` and `REPORTS_TO_TEST_SENDER` are blank in `.env` and both GitHub secrets are deleted. Reports and replies go ONLY to squad_1@pg27.mesaschool.co; only squad_1 can change rules. Position cap confirmed 10.0%. History: the cap was changed by test emails (10 -> 15 -> 10 -> 9 -> 10, all `email:test_sender`); no squad_1 email has been received yet.
- GitHub's own cron has not fired for this repo (observed 14-15 Dec). Primary scheduler = cron-job.org -> `workflow_dispatch` (owner's account; token never in the repo); GitHub's cron is a backup. Double triggers are harmless (see DEPLOYMENT).

## Session handoff
- Repo: github.com/namratha072004/anchorline-pilot (PUBLIC since 16 Dec 2026; history and Actions logs scanned for secrets: none found). Neon project `anchorline-pilot` (aws-us-east-1). Vercel project `anchorline-pilot` (root `web`).
- Next steps, in order: (1) replace the invalid Gemini keys 2 and 3 if wanted; (2) watch the scheduled `trade` runs place the first order; (3) fix Gmail (app password) and send the first report; (4) add `DATABASE_URL` to Vercel and redeploy; (5) send a test email from squad_1 and confirm "Applied:" in the next report; (6) final sync.
- Local `.env` was copied from `~/Desktop/anchorline.env` (the file was not in the project folder).

- Dashboard: `/settings` (read-only list of all rules and fixed rubrics; editing is by squad_1 email only, because the dashboard has no login).

## Owner-approved buying exceptions (17 Dec 2026)
- `deal_buy_threshold` 6.5 (deal events only), `reduced_buy_floor` 6.0 and `reduced_buy_pct` 2.0 (bullish named events scoring 6.0 to 6.99). Logged in `rules` with changed_by "owner-approved 17 Dec 2026". Not changeable by email. The 7.0 bar and everything else is unchanged. Trades opened this way carry a "[Deal exception (owner-approved) ...]" or "[Reduced-size entry (owner-approved) ...]" prefix in their reason, visible on /karthik.

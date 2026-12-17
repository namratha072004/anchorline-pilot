# Changelog

## 2026-12-15: only article-level links may open a trade
- **What:** new `links.is_article_url`. News whose link is a category, tag, search or listing page (e.g. `prnewswire.com/news-releases/biotechnology-list/`, `businesswire.com/newsroom/industry/...`) is stored as `filtered` and never judged. The safety gate also refuses any buy whose `source_url` is not article-level (defence in depth). 5 already-stored unjudged events were moved to `filtered`.
- **Why:** the owner asked before submission: a listing page shows whatever is newest today, so it cannot prove why a trade was made.
- **Result on real data (last 4 days):** SEC 0/179, Fed 0/20, PR Newswire 0/4 rejected; Alpaca news 10/198 rejected (businesswire newsroom pages, a forum post, one real article with a 4-digit id: rejecting is the safe direction).
- **"The CAI trade":** no such trade exists in this system. Neon `trades` = 0, `decisions` with action buy = 0, Alpaca paper account has no orders and no positions (equity = cash = $100,000, checked 16:19 UTC). Nothing to repair; the rule above prevents it from happening.
- **Tests:** 13 new/updated. Fixture links in 3 old tests (`"u"`, `https://x/y`, `https://news.example/apple-guidance`) were replaced by realistic article links, because the old fixtures were not real article links; no assertion was loosened.

## 2026-12-15: cron-job.org is the primary scheduler
- **What:** the owner set up cron-job.org to call GitHub `workflow_dispatch` for the slots (report 13:37, trade 14:37 then every 30 min to 20:37, close 20:47, learn 21:23, Mon-Fri UTC). GitHub's own `schedule:` is kept only as a backup. `pilot.yml`: dispatch input `job` is now a fixed choice (report, trade, close, learn) and an unknown value fails the run. I stopped my own laptop timer (it was a second timer).
- **Why:** GitHub's cron produced 0 scheduled runs on 14-15 Dec (config checked: Actions enabled, workflow active, default branch main, valid cron). Autonomy cannot depend on a laptop.
- **Double-trigger safety:** concurrency group (already there) + new run-level duplicate guard `run.recent_duplicate` (same-kind run finished OK within 20 min -> the second is skipped and says so; failed runs do not block a retry) + existing one-report-per-date guard + `client_order_id` + one decision per event. 4 new tests.
- **Docs:** README, ARCHITECTURE (diagram + table), DEPLOYMENT, RUNBOOK, components map (JSON, SVG, PNG re-rendered). No token is in the repo.
- **Observed:** the 13:37 slot ran from my timer (report sent), and a second `workflow_dispatch` at 13:42 skipped with "report already sent today" (idempotency working).

## 2026-12-15: report shows only a count for other senders
- **What:** the evening report now says "N email(s) from other senders were ignored" with no domains. Deleted ~500 old `emails_log` rows of other senders (my own earlier over-logging of the inbox backlog); only squad_1 and test-sender rows are kept.
- **Why:** the report goes to a shared address and the domain list (banks, newsletters) revealed what is in a real person's inbox. Stricter, not weaker: the matching test now also asserts the domain is absent.

## 2026-12-15: reports go to the test address while testing
- **What:** `REPORTS_TO_TEST_SENDER=true` (env / GitHub secret, blank = off) makes reports and email replies go to `TEST_SENDER_ADDRESS` instead of squad_1. `config.report_recipient()` is the single place that decides; `emailer.send_mail` refuses any other address (and refuses squad_1 while test mode is on). squad_1 can still change rules (inbox unchanged).
- **Why:** the user cannot read squad_1 (the professor's test address), so no one could see reports or replies during testing. User instruction: use only the two own Gmails for now, switch back at submission.
- **How to undo (REQUIRED before submitting):** set `REPORTS_TO_TEST_SENDER` blank in `.env`, delete the GitHub secret `REPORTS_TO_TEST_SENDER` (and `TEST_SENDER_ADDRESS`), reset the cap to 10%.
- **Tests:** 2 new (default recipient is squad_1; test mode sends only to the one test address and refuses everyone else).

## 2026-12-15: optional test sender
- **What:** `TEST_SENDER_ADDRESS` (env, blank by default) lets ONE extra exact address act like Karthik for testing the email path. `inbox.sender_policy` decides who may change rules; `check_auth` takes the trusted domain, so the test address must pass DKIM/SPF/DMARC for its own domain (gmail.com), never for another. Same whitelist, bounds and risky-phrase refusals. Report shows it as "TEST SENDER (testing only)"; inbox note warns while active; rule source is `email:test_sender`.
- **Why:** the user wants to test the email path from a second Gmail before the real squad_1 mail arrives.
- **Risk / how to undo:** while set, that one address can change rules. Blank it in `.env`, delete the GitHub secret `TEST_SENDER_ADDRESS` before the assessment. Replies and reports still go only to squad_1.
- **Tests:** 6 new (off by default; works when set and authenticated; fails with wrong-domain or failed auth; cannot go live or exceed bounds; other Gmail senders still ignored; cannot equal the squad address).

## 2026-12-14: first build
- **What:** repo, Neon project and schema, Vercel project; worker pipeline (collect → filter → Gemini judge → score → safety gate → Alpaca paper order → log), exits (time, -3%, +4%), learner, inbox handler (squad_1 only, DKIM/SPF aligned, whitelist + bounds), evening report, GitHub Actions schedules, 3-page dashboard (light/dark), evals, docs, components map redrawn as built.
- **Why:** pilot window had already started; trading loop first, then email, dashboard, docs.
- **How / decisions:** pure functions for rubric and gate so they are testable; code (not AI) computes four of six score parts and the total; every event judged once (`decisions.event_id` UNIQUE); orders use `client_order_id`; dry run runs in a transaction that is rolled back.
- **Not done / blocked:** no Gemini key (AI judge unexercised live), no Gmail credentials (report and inbox untested live), Vercel `DATABASE_URL` not set (owner action).

## 2026-12-14: verification
- Evals: 57 passed, 0 failed (local and CI). Nothing was weakened to get there; the 10% cap, cash, paper-only, forged-email and injection cases are all in.
- Cloud dry run on Actions OK. Dashboard checked in light and dark. Vercel deployment protection turned off for this project so the link opens without login.
- Added a cap of 40 market-data lookups per run so one run cannot exceed the Actions time limit.
- Still blocked: Gemini key, Gmail credentials, Vercel `DATABASE_URL` (see PROJECT_CONTEXT Status).

## 2026-12-14: live AI
- Gemini key 1 set (local + GitHub secret). Live model discovery picked `gemini-3.8-flash`. Keys 2 and 3 invalid (HTTP 401).
- Two real trade cycles: 12 events judged, 0 bought (all correctly skipped). `ai_calls` logs tokens and key slot.
- **Change:** AI-call ordering now boosts items with concrete catalyst words and demotes bare SEC 8-K headers (`rubric.catalyst_hint`). Why: the first cycle spent all 6 calls on content-free 8-Ks that could never pass. Ordering only; the buy threshold and every other rule are unchanged.
- **Change:** events for tickers Alpaca has no data on are marked filtered instead of being retried every run.

## 2026-12-15: Gmail live + privacy
- Gmail app password for the school account works (IMAP + SMTP). Secrets set on GitHub.
- **Fix (privacy):** the inbox reader walked the whole unread backlog and the report listed every ignored subject. Now: only mail from the last 5 days (`UNSEEN SINCE`), the report shows other senders as count + domains only, the public dashboard hides their address and subject. Backlog log rows deleted. Regression test `test_report_never_lists_subjects_of_other_senders`.
- **Fix (schedule):** no scheduled run fired on 14 Dec (only manual ones). Moved cron minutes off :00/:30, added a backup report slot. Cause not proven: GitHub gives no log for dropped crons. Still a risk to watch at 13:07 UTC.


## 15 Dec 2026, dashboard URL correction
- **What:** docs pointed at `anchorline-pilot.vercel.app`, which is another owner's app (shows a CAI trade that is not in this system's Neon DB or Alpaca account). This project's real URLs are `anchorline-pilot-zeta.vercel.app` and `anchorline-pilot-mesa-ai1.vercel.app`.
- **Why:** found while checking a reported CAI trade: Neon has 0 trades, Alpaca has 0 orders in any status. I had wrongly reported the dashboard as working after looking at the wrong URL.
- **Found:** real dashboard is HTTP 500 (`DATABASE_URL is not set on the server`, project has no Vercel env vars); recent Git deploys are Blocked (no Git account for commit author).
- **How:** docs/PROJECT_CONTEXT.md row corrected. No code change.

## 15 Dec 2026, inbox reply fixes
- **What:** (1) a change email with a blank subject now gets the reply subject "Re: (no subject)" instead of "Re: "; (2) a failed reply is no longer swallowed: the run note says "REPLY FAILED: ..." (it used to `pass`, a silent failure); (3) the run note now says "from a trusted sender", since in test mode it is not squad_1.
- **Why:** the owner sent a 9% cap email with no subject and saw no reply. The system had applied it (rule id 27, 18:37:58 UTC) and replied with subject "Re: ", which was easy to miss.
- **How:** `worker/anchorline/inbox.py`; one test added in `evals/test_email.py` (a light source-level check, not a behavioural mail test). Email tests: 29 passed. Full suite runs in CI on push.

## 15 Dec 2026, optional `inbox` job
- **What:** new `inbox` job (email only) in `pilot.yml` and `run.py`; separate concurrency group.
- **Why:** a change email waited up to 30 min (next trade run) before being applied and answered; the owner found that slow.
- **How:** the owner adds one cron-job.org timer (see docs/DEPLOYMENT.md). I did not touch the cron-job.org account. The `job` choice list now has a 5th value, `inbox`, which the owner's "exactly four values" note did not cover: flagged for the owner.
- **Also:** processed the pending 10% email by hand with the same `process_inbox` code (rules id 28, email 826, 18:48 UTC).

## 16 Dec 2026, commit author fixed for Vercel
- **What:** repo-local git author is now the GitHub noreply address of `namratha072004`; this commit is the first with it.
- **Why:** Vercel blocked every deploy since ~16:00 UTC on 15 Dec ("couldn't find a Git account for the commit author"): the old author was a Mac hostname address linked to no account. `DATABASE_URL` was added to Vercel by the owner at ~10:30 UTC.
- **How:** `git config user.email/name` (local only), no history rewritten.

## 16 Dec 2026, Part B (no change to trading rules) and Proposal A
- **Duplicate-run guard 20 -> 4 minutes** (`worker/anchorline/run.py`, `GUARDED`): a 10-minute cadence is no longer skipped; a double-fire of one slot still is. New test.
- **/karthik Emails table:** any sender other than squad_1 now shows only "other sender" (no domain, subject or auth header) (`web/lib/data.ts`).
- **README:** trade-count vs quality trade-off.
- **docs/PROPOSAL_A.md:** proposals A1-A5 plus broker-side stop analysis. Proposals only; nothing applied, awaiting owner approval.
- Stop-loss/take-profit are already checked at the start of every `trade` run (`check_exits`).

## 16 Dec 2026, newswire attribution and end-of-window rule (approved subset of PROPOSAL_A; the 7.0 bar and sizing are unchanged)
- **Newswire by real publisher** (`news.py`): an Alpaca-news item whose link is on prnewswire / globenewswire / businesswire / accessnewswire is attributed to that newswire (trust 0.6, tier "newswire", the brief's own table) instead of "other feed" (0.4). New sources: GlobeNewswire, Business Wire, ACCESS Newswire. The dedupe hash still uses the original source, so nothing is judged twice. Effect on the stored history: it would have added 1 buy (INMD, 7.09) out of 95.
- **End of window** (`rules.py`, `trader.py`, `gate.py`): new rules `window_end_date` = 2026-12-18 and `last_buy_utc_on_window_end` = 19:30 (neither can be changed by email). A buy's due date is `min(entry + hold_days, window_end_date)`; open positions use the same cap, so the 20:47 UTC closing check on Fri 18 Dec sells everything; after the window any trade run sells leftovers; the gate refuses new buys after 19:30 UTC on 18 Dec and after that day. Stop-loss and take-profit already allow same-day exits.
- 19 new evals in `evals/test_window.py`. `docs/SOURCE_GAPS.md`: research on uncollected sources (nothing added).
- **Privacy:** the run-history note "report sent to ..." no longer prints the test address (`report.py`); stored notes cleaned.

## 16 Dec 2026, switch to squad_1 and public-repo secret scan
- **Switch (owner said "switch now"):** test sender and test recipient removed (`.env` blanked, GitHub secrets `TEST_SENDER_ADDRESS`, `REPORTS_TO_TEST_SENDER` deleted). Verified in code: `report_recipient()` = squad_1; `sender_policy` accepts only squad_1; old test address now None. Cap 10.0%.
- **Scan after the repo became public:** all 21 commits / all refs searched for the exact values in `.env` (Alpaca key and secret, Gemini keys, Neon URL, password and host, Gmail app password) and for key/token/URL patterns; GitHub Actions logs of every run searched for the same. See the result in the owner's report. `.env` was never tracked.

## 16 Dec 2026, judging capacity (the 7.0 bar and every brief rule are unchanged)
- **Ranking** (`rubric.catalyst_tier`, `trader.prefilter`): tier 0 earnings/FDA/M&A/contracts/SEC 1.01-2.01-2.02, then ordinary news, then bare SEC headers, then routine analyst notes last. Ordering only.
- **Pacing** (`trader.judge_allowance`, `run.py`): per-run allowance from the AI budget left and the runs left before the close; ceiling `max_judgements_per_run` 12 (was 6); stops at 90% of the kill level so the kill-switch cannot trip mid-session. New rules `ai_reserve_pct` 10, `run_interval_minutes` 10.
- **Summaries stored + 8-K press-release text** (`002_news_summary.sql`, `news.fetch_filing_text`): the AI now sees more than a headline. Migration applied to Neon before the push (additive).
- Tests: `evals/test_capacity.py` (23); `conftest` now applies every migration in order.

## 16 Dec 2026, read-only Settings page
- What: new `/settings` page (nav link "Settings") listing every rule with its live value, default, the range an email may set, and who last changed it, plus a "Fixed in code" list (score weights, trust learning, paper-only).
- Why: the owner asked for all rubrics in one place on the dashboard for the responsible person.
- Decision: read-only. The dashboard has no login, so an edit box would let anyone change the pilot and would break the brief's rule that only a verified squad_1 email changes rules. The page says how to change a rule by email.
- How: `web/app/settings/page.tsx`, `web/lib/settings_meta.ts`, `settings()` in `web/lib/data.ts`; `evals/test_settings_page.py` keeps the page in step with `rules.py` (every rule listed, defaults match, email label only where BOUNDS allows).

## 17 Dec 2026, two owner-approved buying exceptions and a stricter link filter
- What: (1) deal events (cash offer with a stated per-share price, or a definitive merger/buyout agreement, from an SEC filing, company release or named newswire) are bought from score 6.5 at normal size; (2) a bullish idea scoring 6.0 to 6.99 with a named event (not an analyst rating/price-target note, not a bare 8-K header), an article-level link and the source's required confidence is bought at 2% of the portfolio, normal stop-loss and 3-day exit. Nothing below 6.0. The 7.0 bar, 5%-10% sizing, 10% cap and every other rule are unchanged.
- Why: the owner approved both on 17 Dec 2026 to admit defensible events the 7.0 bar was missing, after a replay of the previous 3 days (0 deal events and 5 reduced-size candidates: INMD, KGS, AAPL, GLNG, NVO).
- Decision details: the owner's wording left open whether a bearish or neutral view could be bought; I added "AI view must be bullish" (otherwise 9 of the 20 candidates would have been neutral or bearish buys) and the owner approved it. "Named event" is enforced by `rubric.is_named_event` (catalyst tier 0 or 1).
- How: `rules.py` (`deal_buy_threshold` 6.5, `reduced_buy_floor` 6.0, `reduced_buy_pct` 2.0; not email-changeable), `rubric.py` (`is_deal_event`, `entry_mode`, `is_named_event`, `mode_position_pct`), `trader.py` (decision uses the mode and tags the stored reason), `gate.py` (`size_buy` pct override; cap and cash checks unchanged), `evals/test_exceptions.py` (27 tests).
- Also: the article-link filter now rejects sector/section pages such as finanznachrichten.de/nachrichten-branche/pharma.htm, which it used to accept.
- Rejected: porting the look of another Vercel app (anchorline-pilot.vercel.app) was tried locally and dropped at the owner's request; nothing from it is in the repo.

## 17 Dec 2026, dashboard design refresh (design only)
- What: new look for all pages: navy header with brass accent, serif headings, mono labels, latest-decisions strip, a hero per audience with a market-open indicator and a 5-day pilot tracker, KPI cards (first one highlighted), section headings above their cards, an "On this page" list on /karthik. Light and dark themes both checked by screenshot; `?theme=light` or `?theme=dark` forces one.
- Why: the owner asked for the look of another dashboard they supplied; only the design was taken, none of its numbers, text or features (see `design-refs/`).
- How: `web/app/globals.css`, `layout.tsx`, `components/{Hero,Toc,NavLinks,Ticker,ui}.tsx`, page files. No data or trading logic changed.

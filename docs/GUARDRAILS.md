# Guardrails

## Audit table (checked against code)
| Guardrail | Status | Where enforced | Tested by |
|---|---|---|---|
| Paper-only URL at startup | present | `config.assert_paper`, `Alpaca.__init__` | test_01 |
| Paper-only URL before every order | present | `Alpaca.place_market`, `gate.gate_check` | test_01 |
| Max 10% per stock (bounded by email rule) | present | `gate.size_buy`, `gate.gate_check` | test_02 (+500 random cases) |
| Cash never negative, no margin, 1% reserve | present | `gate.size_buy`, `gate.gate_check` (uses cash, not buying power) | test_03 |
| Reason + news link required | present | `gate.gate_check` | test_04 |
| Time exit at hold limit, AI not consulted | present | `trader.check_exits`, `rubric.exit_decision` | test_05 |
| Stop-loss -3%, take-profit +4% | present | `rubric.exit_decision` | test_14 |
| Stale news (>24h) skipped before AI | present | `trader.prefilter` | test_06 |
| Same story judged once; event judged once | present | `news.store`, `decisions.event_id` UNIQUE | test_07 |
| News text is data, fenced in `<news>`; AI output cleaned to a fixed schema; code decides | present | `judge.py` | test_11 |
| Only verified squad_1 email changes rules; bounds + whitelist in code | present | `inbox.py`, `rules.BOUNDS` | test_08-10, 17 |
| Other senders: headers only, body never fetched, mail never modified | present | `inbox.process_inbox` (readonly IMAP, BODY.PEEK) | test_08 |
| Other senders' subjects/addresses never reach the report or the public dashboard (count + domain only); inbox limited to the last 5 days | present | `report.build_report`, `web/lib/data.ts`, `inbox.process_inbox` | test_report_never_lists_subjects_of_other_senders |
| Optional TEST sender (`TEST_SENDER_ADDRESS`, blank = off): one exact extra address, authenticated against ITS OWN domain, same whitelist and bounds; report flags it as testing only. MUST be blank for the assessment | weak by design (testing aid) | `inbox.test_sender`, `inbox.sender_policy` | test_test_sender_* |
| Only an article-level link can open a trade (category/tag/search/listing pages refused at ingest and at the gate) | present | `links.is_article_url`, `news.store`, `gate.gate_check` | test_18_* , test_event_with_a_listing_page_link_is_filtered_and_never_judged |
| Double trigger of a slot is harmless (concurrency group, run-level duplicate guard, one report per day, client_order_id) | present | `pilot.yml`, `run.recent_duplicate`, `report.py` | test_second_trigger_of_the_same_slot_is_skipped and 3 more |
| Outbound email only to squad_1 (the optional test recipient is OFF since 16 Dec 2026: secrets deleted) | present | `emailer.send_mail`, `config.report_recipient` | test_email_mail_only_goes_to_squad_1, test_reports_go_to_squad_1_unless_test_mode_is_on |
| AI cost alert + kill switch (stops new AI calls and new buys; exits still allowed) | present | `cost.py`, `gate.py` | test_ai_kill_switch |
| Drawdown halt (assumed 5%) | present | `gate.gate_check` | test_drawdown_halt |
| Idempotent orders | present | `client_order_id = anch-<decision>-buy/sell`, UNIQUE event | test_event_never_judged_twice |
| Every run logged; failures shown in report | present | `runs`, `run.py`, `report.py` | test_12, test_13 |
| Halt switch | present | rule `trading_paused` (email "pause trading") | test_paused_rule |
| Secrets out of repo | present | `.gitignore`, env-only | checked before each push |
| Verified live on Actions with real Gemini | present (cloud trade run ok, key 1) | | |
| End of pilot window | present | `trader.effective_due`/`buys_closed_reason` (rules `window_end_date`, `last_buy_utc_on_window_end`), gate `buys_closed`; closing check 20:47 UTC sells everything on 18 Dec; no email can change these rules |
| Publisher-based source trust | present | `news.publisher_source`: Alpaca items on newswire domains use that newswire's trust (0.6 per the brief) |

## Guardrail questions (Mihir B1)
- **Silent failures and what makes each loud:** collection error (stored in `runs.notes`, report "PROBLEMS"); AI down or out of budget (report says "no trades because AI unavailable"); inbox login failing (note "INBOX ERROR/NOT CONFIGURED" in report); missed cron (dashboard shows last run time); failed order (note + report); report send failing (3 retries, then `daily_reports` keeps the body with SEND FAILED, run marked failed).
- **No good answer:** no trade, and say why. Quiet days are allowed.
- **Where a human would be needed, and what one wrong output costs:** a bad buy costs at most 10% x ~3% stop-loss ≈ 0.3% of the paper portfolio (gap risk aside). The human is replaced by the safety gate (check 07 = No by design).
- **Where friction is added:** score >= 7, confidence >= 0.55 to 0.8 (more for low-trust sources), liquidity filter, one position per ticker, 1% cash reserve, email auth + bounds.
- **Owner:** builder (system), Karthik (pilot decisions).
- **Which error is worse:** a false positive (bad buy) is worse than a false negative (missed trade), so every threshold biases to skip.
- **Escalation path:** evening report + halt rules (paper breach halts and emails; drawdown halts new buys).

## Feedback loop (Mihir B2): the source-trust learner
Act = trade; Signal = closed P&L (+1 if > +0.5%, -1 if < -0.5%, else 0); Capture = source + reason + result in `trades`/`decisions`; Store = `sources`, `trades`, `source_trust_log` (with trade id); Retrieve = trust read at the next run; Apply = trust sets the source-trust score (10% of the buy score) and raises the confidence required (0.55 base + 0.25 x (0.9 - trust), clamped 0.5 to 0.8).
**Failing means:** trust for every source drifting to the 0.2 floor, or trust never moving after 10 closed trades. **Bad-day edits do not** swing it: one trade moves trust by a smoothed step of 20% of the gap (e.g. 0.80 → 0.68).

## Five trust parameters (Mihir)
| Parameter | How this build meets it |
|---|---|
| Predictable | Rule changes announced in the report ("Applied: ..."); versioned in `rules`; defaults documented |
| Honest | Says when unsure or failing: "no trades because X", low confidence skips, completed-trades-vs-20 stated plainly |
| Verifiable | Every trade shows reason, score parts and news link on the dashboard and in the report |
| Responsive | Dashboard shows last run, last update time, run history |
| Recoverable | `trading_paused` halt, safe fallback to no-trade, idempotent jobs, rolled-back dry run; undo = the position is simply sold by the next exit rule |

| Settings page is read-only | present | `web/app/settings/page.tsx` has no write path; rule changes only via verified email (`worker/anchorline/inbox.py`); `evals/test_settings_page.py` keeps it in step with `rules.py` |

| Buying exceptions are narrow and floored | present | `rubric.entry_mode` (never below `reduced_buy_floor` 6.0; deal bar 6.5 only for `is_deal_event`; reduced size 2%); gate and 10% cap unchanged; `evals/test_exceptions.py` |
| Section/category pages are not articles | present | `links.is_article_url` rejects sector/section pages; `evals/test_exceptions.py` |

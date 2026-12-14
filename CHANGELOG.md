# Changelog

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

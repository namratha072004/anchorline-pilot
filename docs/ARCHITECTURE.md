# Architecture

```mermaid
flowchart LR
  CRON[cron-job.org] -- workflow_dispatch --> GHA[GitHub Actions pilot.yml]
  BACKUP[GitHub cron: backup only] -.-> GHA
  GHA --> W[Worker python]
  NEWS[Alpaca news / SEC EDGAR 8-K / PR Newswire RSS / Fed RSS] --> W
  MAIL[Gmail IMAP read-only] --> W
  MKT[Alpaca market data] --> W
  W <--> DB[(Neon Postgres)]
  W -- one event, JSON only --> GEM[Gemini Flash]
  GEM --> W
  W --> GATE{Safety gate}
  GATE -- pass --> ALP[Alpaca PAPER orders]
  GATE -- veto --> DB
  W --> SMTP[Gmail SMTP: report to squad_1 only]
  DB --> WEB[Next.js on Vercel, server-side reads]
```

## Components (all exist in code)
| Component | Code | Choice | Core value? | Maintainer / if it fails / switching cost |
|---|---|---|---|---|
| Scheduler | cron-job.org (primary) calls `workflow_dispatch` on `.github/workflows/pilot.yml`; GitHub's own cron lines are a backup | cron-job.org + GitHub Actions | No: buy | The owner (cron-job.org account) and GitHub. Why: GitHub's cron did not fire for this repo (0 scheduled runs, 14-15 Dec). A missed run = a later run catches up; a double trigger is harmless (concurrency group, run-level duplicate guard in `run.py`, one report per day, `client_order_id`). Switching cost: low (one HTTP call per slot). No token is stored in the repo |
| Market data | `alpaca.py` | Alpaca data API (IEX real-time, SIP delayed bars) | No: buy | Alpaca. Failure = event skipped with a note; low |
| Inbox | `inbox.py` | Gmail IMAP, read-only | No: buy | Google. Failure = loud note + report line; rules stay as they were |
| Memory | `db.py`, migrations | Neon Postgres | No: buy | Neon. Failure = run fails loudly, no orders; medium |
| News sources | `news.py` | Official APIs/feeds, no scraping | No: buy | Each publisher. One source failing never stops the rest |
| Filter | `trader.prefilter`, `news.store` | code | Partly | Me. Drops old, duplicate, non-single-stock, illiquid |
| AI analyst | `judge.py`, `gemini.py` | Gemini Flash | No: rent | Google. Model name looked up live; failure = no trade + reason |
| Safety gate | `gate.py` | code | **YES: built** | Me. It is the human-review substitute |
| Rubric / sizing / exits | `rubric.py` | code | **YES: built** | Me |
| Alpaca paper | `alpaca.py` | Alpaca paper API | No: buy | Alpaca. Failure = no order, logged |
| Learner | `learner.py` | code | **YES: built** | Me |
| Reporter | `report.py`, `emailer.py`, `web/` | Gmail SMTP + Next.js/Vercel | No: buy | Google / Vercel |

## Rent vs own (A4a)
1. Can the data leave? Yes. Only public news text goes to Gemini. No personal data. Email bodies from squad_1 (a settings request) go to Gemini; bodies from anyone else never leave the inbox.
2. Is a small model enough? Yes: Gemini Flash scoring one headline into JSON.
3. Cost at this volume? Free tiers. We own nothing.
4. Who maintains it? No IT team, so rent everything (Neon, Vercel, GitHub Actions, Gmail, Gemini).

External touchpoints and owner of change risk: Alpaca (API changes, paper account reset), Gemini (model deprecation: the model is picked from the live model list, fallback name in `gemini.py`; free-tier limits change: budget is a rule), Neon (free-tier storage/compute), Vercel Hobby, GitHub Actions minutes, Gmail (app passwords), SEC (needs a User-Agent), PR Newswire/Fed RSS (feed format). Builder owns all fallbacks; Karthik owns pilot decisions.

## Agent check (B4)
This does **not** need an agent. The steps are fixed and known (collect, filter, judge, gate, order). The LLM judges one event and returns JSON; code decides everything else. No framework, no tool use by the LLM, retries capped at 4 per call, so there is no unbounded loop.

## Scraping check (B6)
Official API/feed first; no page scraping. Exact sources: Alpaca news API (`/v1beta1/news`), SEC EDGAR current-filings Atom feed + `company_tickers.json`, PR Newswire RSS `news-releases-list.rss`, Federal Reserve RSS `press_all.xml`. Tried and NOT used: GlobeNewswire RSS (403 for automated clients), Business Wire (needs a channel id). Alpaca items whose link is on a newswire domain are attributed to that newswire (PR Newswire, GlobeNewswire, Business Wire, ACCESS Newswire; trust 0.6) instead of "Alpaca news" (0.4). Uncollected sources and expected extra candidates: `docs/SOURCE_GAPS.md`.

## Decisions worth defending in the viva
- Code computes freshness, not-priced-in, liquidity and trust; the AI only scores catalyst and surprise. Why: numbers code can measure should not be guessed by a model, and it keeps the arithmetic auditable (the spec allowed either; this deviates from "AI returns each part").
- A single `decisions.event_id` unique key means an event is judged once, ever.
- Email auth requires DKIM/SPF/DMARC pass **aligned to mesaschool.co**, not just any pass: a forger with their own valid DKIM would otherwise pass.

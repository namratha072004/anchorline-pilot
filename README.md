# Anchorline Capital: news-driven paper-trading pilot

A family office (Coimbatore, 14 families) wants to know whether an AI can trade US stocks unattended. This pilot trades a **$100,000 Alpaca PAPER account** (prices are real, money is not) from public news, under hard rules. Learning exercise, not investment advice.

**How it works (a pipeline, not an agent):** cron-job.org triggers a GitHub Actions run (workflow_dispatch; GitHub's own cron is only a backup), which wakes the worker → collects public news (Alpaca news, SEC EDGAR 8-K, PR Newswire RSS, Federal Reserve RSS) and reads the inbox → code filters junk and duplicates → Gemini Flash scores ONE event at a time (JSON only) → code computes the score, sizes the position and runs the **safety gate** → Alpaca paper order → everything logged in Neon Postgres → evening report email + live dashboard. Source trust is learned from closed trades.

**Pilot rules:** every buy has a specific news reason and link · sold within 3 trading days (also -3% stop, +4% take-profit) · max 10% per stock · cash only, no margin/shorting · quiet days allowed (no trade beats a bad trade) · only a verified email from squad_1 can change a rule, within bounds.

Docs: [PRE_BUILD](docs/PRE_BUILD.md) · [ARCHITECTURE](docs/ARCHITECTURE.md) · [GUARDRAILS](docs/GUARDRAILS.md) · [DATA_MODEL](docs/DATA_MODEL.md) · [COST](docs/COST.md) · [DEPLOYMENT](docs/DEPLOYMENT.md) · [RUNBOOK](docs/RUNBOOK.md) · [PROJECT_CONTEXT](docs/PROJECT_CONTEXT.md) · [evals](evals/cases.md)
Dashboard pages: `/karthik`, `/family/demo`, `/anand`.

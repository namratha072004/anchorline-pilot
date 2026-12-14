# PRE-BUILD PACK (Mesa AI build checks). Drafts; assumptions marked.

## A0 Brief
- **Pain:** an analyst spends ~2 hours before every US open reading announcements, filings and news. The committee will pilot an AI only if it works unattended.
- **Users:** Karthik (investment head), the oversight committee, Mr Anand (owner), 14 client families.
- **Outcome:** portfolio return in dollars vs the $100,000 start, under the rules, with >= 20 completed, explainable trades.
- **Journey today:** analyst reads, decides, nobody can audit why.

## A1 The 5 pre-build decisions
1. **Outcome:** portfolio return in $ vs $100,000. Not trades made, not news read.
2. **Baseline:** $100,000 start and a do-nothing benchmark (return $0). Human baseline: **not in the case**.
3. **Workflow redesign:** AI reads and judges one event; code enforces rules and exits; no human intervenes during the pilot, Karthik reads the evening report. **Capability ceiling:** 10% cap per stock and cash limits; ~4 good events/day would be needed to reach 20 completed trades in ~5 days. This is a real limit: the window is 5 days and holds last up to 3 trading days, so a trade opened on 17-18 Dec can only complete inside the window if a stop-loss or take-profit fires. Reaching 20 completed trades is therefore at risk, and the report says so honestly instead of lowering the quality bar.
4. **Measurement plan:** primary = return vs baseline; lag until trades close = up to 3 days; early warnings = trade without link, position > 10%, negative cash, AI cost over cap, failed runs (all shown on the dashboard and in the report).
5. **Kill criteria:** early = any rule breach (over 10%, negative cash, non-paper endpoint) halts trading at once. Lagging = drawdown beyond an ASSUMED 5% halts new buys and escalates in the report.

## A2 The 9 checks
| # | Check | Group | Question | Evidence from the case | Answer |
|---|---|---|---|---|---|
| 01 | Problem is real | Kill switch | Does the pain exist today? | 2 hours of analyst reading every day | Yes |
| 02 | Workflow repeated | Kill switch | Does it recur? | Every US trading day | Yes |
| 03 | Input available | Kill switch | Can the system get its input? | Public news, SEC filings, Alpaca data are free APIs/feeds | Yes |
| 04 | Output valuable | Sizing | Is the output worth something? | Time saved + auditable reasons | Yes |
| 05 | Impact measurable | Sizing | Can we measure it? | Dollar return vs $100,000; completed trades | Yes |
| 06 | Failure risk OK | Boundary | Can a wrong output be survived? | Paper money only; 10% cap; stop-loss | Yes |
| 07 | Judgment protected | Boundary | Does a human review risky calls? | Nobody is awake, so a code safety gate replaces human review | **No (by design)** |
| 08 | ROI worth it | Sizing | Is cost < value? | Cost is ~$0 (free tiers); value of analyst time not in the case | Uncertain |
| 09 | Owner clear | Boundary | Who owns it? | Karthik (pilot), builder (system) | Yes |

**The Cut:** Mr Anand's "everything in the hottest stock" is refused by checks 06 and 07 (one wrong call could wipe out the portfolio and no human is there to stop it). We build diversified positions with a 10% cap instead.

## A3 Components map
`components_map.png` (source `components_map.json`), redrawn at the end so every box matches what is built.

## A4a Rent vs own, A4b cost module, A4c build vs buy and trust
See [ARCHITECTURE](ARCHITECTURE.md), [COST](COST.md), [GUARDRAILS](GUARDRAILS.md).

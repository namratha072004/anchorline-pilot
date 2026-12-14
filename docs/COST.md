# Cost and burn

**Real cost is $0** (Neon, Vercel Hobby, GitHub Actions, Gmail, Alpaca paper, SEC and RSS are free tiers; Gemini is on the user's own free-tier keys). The dashboard shows tokens plus an **ESTIMATED** cost at ASSUMED paid Gemini Flash prices ($0.30 per 1M input tokens, $2.50 per 1M output tokens; unverified, set in `config.py`). It is an estimate, not a bill.

| Item | Value |
|---|---|
| Logged per call | `ai_calls`: model, key slot (never the key), input/output tokens, est. cost, ok, error |
| Cost per run | ≤ 6 event judgements per run (`max_judgements_per_run`), ≈ 600 input + 150 output tokens each → ≈ 4k tokens ≈ $0.0005 est. |
| Per day now | ≈ 14 trading runs + email interpretation: ≤ ~90 calls worst case ≈ $0.01 est. |
| Per day at scale (10x events) | ≈ $0.10 est. (and the free-tier request cap would bind first) |
| Alert / kill switch | Alert at 70%, **kill at 100%** of the ASSUMED daily request budget of 250 requests (rule `ai_daily_request_budget`). Kill = no new AI calls, no new buys (exits still run); the report says so |
| Human analyst comparison | 2 hours/day of analyst time; its money cost is **not in the case** |

**Gemini free-tier limits (not verified):** Google's docs say limits apply **per project, not per key**, so keys from one project share one limit; RPD resets at midnight Pacific. Google no longer publishes a fixed table (see AI Studio for live numbers); third-party and forum figures conflict (20 to 1,500 requests/day for Flash). The 250/day budget is therefore an **assumption**; edit the rule if AI Studio shows otherwise. Failover to keys 2/3 only helps if they are in different projects.
**Model name:** looked up from the live models list at run time (highest stable `gemini-<ver>-flash`); fallback `gemini-3.7-flash` is from a docs search, not verified against a live call (no key yet).

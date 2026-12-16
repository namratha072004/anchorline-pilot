# Proposal A: more completed trades without lowering quality
**Status 16 Dec 2026:** the owner approved ONLY the newswire-publisher classification (A2) and the end-of-window rule (A4); both are applied (see CHANGELOG). The 7.0 bar and sizing (A3) are unchanged. B3 stays unbuilt.
Written 16 Dec 2026 ~11:00 UTC from the stored decisions (95 judged since 14 Dec: 1 buy, 94 skips).

## A1. The 10 best skipped candidates
Score = code-computed total out of 10 (buy bar 7.0). "AI skip" = the AI itself answered "skip" even though bullish, so no score bar would admit it.

| # | Ticker | Score | Headline | Link | Why skipped | Would a careful analyst defend it? |
|---|---|---|---|---|---|---|
| 1 | TEVA | 7.15 | Launches two interchangeable denosumab biosimilars in the U.S. | globenewswire.com/news-release/2026/12/15/3421476/0/en/teva-broadens-u-s-access-to-denosumab-with-launch-of-interchangeable-biosimilars-ponlimsi-and-degevma.html | AI skip | Arguable. A real company-specific launch, but biosimilar launches are largely expected; not a strong buy. |
| 2 | INMD | 6.89 | InMode and BTL settle patent litigation; BTL accepts permanent injunction | prnewswire.com/il/news-releases/inmode-ltd-and-btl-industries-inc-dba-btl-aesthetics-settle-patent-infringement-litigation-with-btl-agreeing-to-permanent-injunction-302964827.html | score 6.89 < 7 and confidence 0.65 < 0.675 needed | **Yes.** Concrete, company-specific, removes litigation risk and blocks a competitor. |
| 3 | KGS | 6.70 | DOJ declines to prosecute Kodiak Gas Services | natlawreview.com/article/doj-declines-prosecute-kodiak-gas-services-first-corporate-resolution-combining | AI skip | Arguable. Removes legal overhang, but no dollar detail. |
| 4 | NBIS | 6.20 | AIB Data Centers names Nebius colocation partner | globenewswire.com/news-release/2026/12/15/3421524/0/en/aib-data-centers-receives-approvals-for-clt1-construction-permits-and-development-agreements-for-three-additional-data-centers-in-spartanburg-county.html | AI skip, conf 0.5 | No. Third party's release, no financial detail. |
| 5 | NVO | 6.15 | ANVISA (Brazil) approves FREHEMGO | prnewswire.com/br/comunicados-para-a-imprensa/anvisa-aprova-frehemgotmdenecimigue-medicamento-da-novo-para-tratamento-de-pessoas-com-hemofilia-a-302967023.html | AI skip | No. Regional approval of a niche product for a mega-cap. |
| 6 | USAR | 6.09 | 8-K: Items 1.01, 7.01 | sec.gov/Archives/edgar/data/1970622/000121390026129151/0001213900-26-129151-index.htm | AI skip, conf 0.3 | No. The system sees only the item headers, not the agreement. |
| 7 | APLD | 5.95 | 8-K: Item 1.01 material agreement | sec.gov/Archives/edgar/data/1144879/000149315226056589/0001493152-26-056589-index.htm | AI skip, conf 0.3 | No. Same: unread filing. |
| 8 | BRBR | 5.90 | Bernstein upgrades BellRing, PT $23 | de.marketscreener.com/boerse-nachrichten/bellring-brands-inc-von-bernstein-zum-kaufen-aufgeruestet-ce7850ded08ef521 | AI skip | No. Routine analyst note. |
| 9 | CNH | 5.90 | BofA upgrades CNH to Buy | marketscreener.com/news/cnh-industrial-poised-to-benefit-from-farm-equipment-rebound-bofa-says-ce7850dfdb8ff02c | AI skip | No. Routine analyst note. |
| 10 | JNJ | 5.77 | 8-K: Item 5.02 executive change | sec.gov/Archives/edgar/data/200406/000020040626000221/0000200406-26-000221-index.htm | AI skip | No. |

Result: **1 clear (INMD), 2 arguable (TEVA, KGS), 7 not defensible.** 19 of the 95 judgements were bullish but declined by the AI itself.

## A2. The bar today and the smallest change
Today: `buy_threshold` 7.0, and AI confidence >= 0.55 + (0.9 - source trust) x 0.25 (0.675 for a 0.4-trust source). Replay on the 95 stored decisions:

| Variant | Buys among the 95 |
|---|---|
| Today | 1 (GRAL) |
| Threshold 6.8 only | 1 (no change) |
| Threshold 6.5 only | 1 (no change) |
| **Classify Alpaca-news items by their real publisher (PR Newswire / GlobeNewswire / Business Wire = "newswire", trust 0.6 per the brief's own table; today they all count as "other feed", 0.4)** | **2 (adds INMD at 7.09)** |

So lowering the threshold admits nothing: the blockers are the AI's own "skip" verdicts and the confidence requirement. The proposed change leaves the 7.0 bar untouched, fixes a mis-classification, and still rejects analyst upgrades, dividend hikes and 8-K stubs. Side effect: the learner then scores newswire and Alpaca-news separately, so GRAL's loss counts against the newswire source it came from. This change also does not meet "20 trades": it adds about 1 in 95.

Not proposed (bigger): fetching the full 8-K text so Item 1.01 filings can be judged on content.

## A3. Smaller positions
Cash and the 10% cap are not what limits trades (1 buy, max 12 open positions). Smaller sizes change loss per trade, not the count. Proposal: keep `position_max_pct` 10 as the hard ceiling (email-changeable, gate-enforced); add a separate sliding-scale rule: 3% at score 7 rising to 4% at score 9+ (`position_min_pct` 3, new `size_top_pct` 4).

| Score | Size now | Proposed |
|---|---|---|
| 7.0 | 5.0% | 3.0% |
| 8.0 | 7.5% | 3.5% |
| 8.44 (GRAL) | 8.6% | 3.72% |
| 9.0+ | 10.0% | 4.0% |

GRAL's -6.87% would have cost about -$255 instead of -$588.

## A4. End-of-window rule
New rule `window_end_date` = 2026-12-18. (a) `exit_due = min(entry + 3 trading days, window_end_date)`; (b) the closing job at 20:45 UTC on 18 Dec sells every open position; (c) no new buys after 19:30 UTC on 18 Dec; (d) stop-loss and take-profit already allow same-day exits (GRAL was bought and sold the same day), so positions opened on 17 or 18 Dec can complete without waiting. Cost: some positions are sold on the last day at whatever the price is; the learner still runs at 21:23 UTC so those trades count as completed.

## A5. Honest trade count
1 completed today. History: 1 buy in 95 judgements over about 1.3 trading days. Judgements are capped by 6 per run, so at 10-minute runs about 220 a day. Three trading days left (16, 17, 18 Dec): about 660 judgements x 1/95 = about 7 buys; with the A2 fix roughly twice that rate. **Realistic: 6 to 10 completed trades by Fri 18 Dec; 14 only if the news flow is unusually strong; 20 is very unlikely (under 5%)** without lowering the quality bar, which the brief forbids. The report and the dashboard already say the target was not reached and why.

## B3. Broker-side stop orders (not built)
Stop-loss today: every `trade` run checks every open position first (`check_exits`), so the delay between checks is the run interval (30 min now, 10 min if the owner adds the timer). A broker-side stop would be an Alpaca stop or bracket (OCO) order placed with the buy, so Alpaca triggers it without waiting for our run. What could go wrong: (1) a stop becomes a market order when hit, so a gap still fills past the stop price (GRAL gapped -6.4%); (2) shares tied up by a resting order cannot be sold by our own time exit or early-sell until it is cancelled, so the code must cancel first; (3) stops do not trigger in extended hours; (4) partial fills and rejected brackets must be reconciled with the `trades` table; (5) a stop sold while our run also sells risks a double sell; (6) it adds an order path that must pass the safety gate and new evals. Net: it narrows the gap between checks but does not remove gap risk.

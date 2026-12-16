# News sources we do not collect (research only: NOTHING here is added)
Measured 16 Dec 2026 ~11:10 UTC from our own database (last 3 days) and by fetching the public feeds once. Counts marked "not measured" could not be verified.

## What we collect today
Alpaca news (Benzinga-fed, last 50 items per poll, single-ticker items only), SEC EDGAR current 8-K Atom feed (last 100 filings per poll; kept only for item codes 1.01, 1.02, 2.01, 2.02, 3.01, 4.02, 5.02, 7.01, 8.01; header text only), PR Newswire RSS (20 items per poll, almost none carry a ticker), Federal Reserve RSS (macro, never a single stock).
Last 3 days stored: 484 non-SEC items + about 300 SEC rows. In the non-SEC headlines, 15 mention earnings/results/guidance, 11 FDA/approval, 31 M&A words, 14 contracts: earnings, FDA approvals and M&A already arrive through Alpaca news.

## The real constraint is judging capacity, not missing sources
Right now 273 fresh events (under 24 h old) are waiting unjudged; only about 34 of them carry a catalyst word. The code judges at most 6 events per run: 78 a day at a 30-minute cadence, 222 a day at 10 minutes. More sources would add to a queue that is not being emptied. The 10-minute cadence (owner's timer) is the cheapest way to see more candidates.

## Candidate additions (not built), with expected extra candidates
| Source | What it adds | Extra candidates (honest estimate) | Notes |
|---|---|---|---|
| SEC 8-K exhibit 99.1 text for Items 2.02 / 1.01 / 2.01 | The press release inside the filing: the actual beat/miss, deal size, acquirer. Today the AI sees only "Item 1.01: material agreement" and scores 2-3 (USAR, APLD). | None new: same filings, but judgeable. Last 3 days we kept 14 (2.02) + 48 (1.01) + 8 (2.01) = 70 filings, about 23 a day, many duplicating a newswire item. | Best value. Needs fetching and trimming one extra document per filing, SEC rate limit 10 requests/s, plus tests. |
| SEC feed depth (count 100 to 200, or poll every 10 min) | Filings missed in bursts after 4 pm ET when more than 100 arrive between polls | Not measured. Our 30-minute polls of the last 100 can drop some in peaks. | Cheap, config only. |
| Alpaca news depth (page past 50 items per poll) | Bursts of headlines between polls | Not measured. | Cheap. |
| GlobeNewswire "public companies" RSS | Releases with an exchange:ticker tag (earnings, deals) | Not measured: the feed returned HTTP 403 to our client. Many are already reachable via Alpaca news. | Needs a different access route or user-agent; unverified. |
| Business Wire feeds | Same | Not measured: the generic feed we tried returned 0 items. Feed IDs are not public in a stable way. | Unverified. |
| ACCESS Newswire RSS | Small-cap releases | Not measured: HTTP 403. | Small caps often fail our liquidity filter anyway. |
| FDA press releases / drug-approval pages | Approvals and safety actions | Not measured: the RSS path we tried returned 404. Item would also need company-to-ticker mapping. Alpaca news already carried 11 FDA/approval headlines in 3 days. | Low incremental value. |
| Company investor-relations RSS (earnings dates and releases) | Primary-source earnings | Not measured; needs a per-company feed list (hundreds of tickers). | Poor fit for a free, no-maintenance build. |
| Earnings calendar (to know who reports today) | Prioritise 2.02 filings and results headlines on report days | Not measured; no free official calendar feed verified. | Would help ordering, not volume. |

## Recommendation (no change applied)
1. Run at a 10-minute cadence so the existing queue is judged (222 judgements a day instead of 78).
2. If anything is added, add 8-K exhibit text for Items 2.02/1.01/2.01 first: it turns about 23 contentless filings a day into judgeable events without lowering the 7.0 bar.


## Update 16 Dec 2026 (afternoon): built
- 8-K press-release text for Items 1.01 / 2.01 / 2.02 is now read at judging time (`news.fetch_filing_text`): the EX-99.x exhibit, else the 8-K body from its first Item; sec.gov only; failure is reported and the header is judged. Tested on 6 real filings (6 of 6 returned the actual release).
- Found while doing it: the summary text of every item (Alpaca, PR Newswire) was collected but never stored, so the AI saw headlines only. Migration `002_news_summary.sql` adds `news_events.summary`; summaries are now stored (up to 1,500 chars) and sent to the judge (up to 1,800 chars).
- Ranking: tier 0 (earnings, FDA approvals, M&A, contracts/awards, SEC items 1.01/2.01/2.02) first, routine analyst rating/price-target notes last (the old ranking boosted "upgrade", which was backwards).

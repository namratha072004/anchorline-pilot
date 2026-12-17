// What the Settings page shows for each rule. Keys must match worker/anchorline/rules.py DEFAULTS;
// "email" is the range an email from squad_1 may set (worker BOUNDS). evals/test_settings_page.py keeps them in step.
export type Meta = { key: string; label: string; why: string; def: any; email?: string };
export const GROUPS: { title: string; items: Meta[] }[] = [
  { title: "Buying (Rubric 1)", items: [
    { key: "buy_threshold", label: "Buy score needed (out of 10)", why: "A trade without a good reason is worse than no trade, so the bar is not lowered to reach 20 trades.", def: 7.0, email: "5 to 10" },
    { key: "position_min_pct", label: "Size at the minimum score (% of portfolio)", why: "Position size starts here at the buy score.", def: 5.0, email: "1 to 25" },
    { key: "position_max_pct", label: "Cap per stock (% of portfolio)", why: "One bad decision must not wipe out the portfolio. Reached at score 9 or more.", def: 10.0, email: "1 to 25" },
    { key: "deal_buy_threshold", label: "Buy score needed for a deal event", why: "Owner-approved exception, 17 Dec 2026: only a cash offer with a stated per-share price, or a definitive merger/buyout agreement, from an SEC, company or named-wire link.", def: 6.5 },
    { key: "reduced_buy_floor", label: "Lowest score for a reduced-size buy", why: "Owner-approved exception, 17 Dec 2026: needs a bullish AI view, a named event, an article link and the usual confidence. Never below this.", def: 6.0 },
    { key: "reduced_buy_pct", label: "Size of a reduced-size buy (% of portfolio)", why: "Used instead of 5% to 10% for scores from the floor up to the buy bar. Normal stop-loss applies.", def: 2.0 },
    { key: "min_confidence", label: "Base AI confidence needed", why: "Raised automatically for less-trusted sources.", def: 0.55 },
    { key: "freshness_limit_hours", label: "News older than this scores 0 on freshness (hours)", why: "Stale news is usually priced in.", def: 24.0 },
    { key: "min_price", label: "Minimum share price ($)", why: "Excludes penny stocks.", def: 5.0 },
    { key: "min_avg_volume", label: "Minimum average daily volume (shares)", why: "Excludes thinly traded stocks.", def: 500000 },
    { key: "max_open_positions", label: "Most open positions at once", why: "Keeps the portfolio diversified.", def: 12 },
    { key: "cash_reserve_pct", label: "Cash never spent (% of portfolio)", why: "Cash only: no margin, never negative cash.", def: 1.0 },
    { key: "include_tickers", label: "Only trade these tickers (empty = all)", why: "Universe filter.", def: [], email: "list of tickers" },
    { key: "exclude_tickers", label: "Never trade these tickers", why: "Universe filter.", def: [], email: "list of tickers" },
    { key: "include_sectors", label: "Only trade these sectors (empty = all)", why: "Universe filter.", def: [], email: "list of sectors" },
    { key: "exclude_sectors", label: "Never trade these sectors", why: "Universe filter.", def: [], email: "list of sectors" },
  ] },
  { title: "Selling (Rubric 2)", items: [
    { key: "hold_days", label: "Sell by the end of trading day N after entry", why: "Brief rule: every position is sold within 3 trading days.", def: 3, email: "1 to 10" },
    { key: "stop_loss_pct", label: "Stop-loss (% down from entry)", why: "Checked on every trade run (every 10 minutes), so a fast fall can overshoot.", def: 3.0, email: "0.5 to 20" },
    { key: "take_profit_pct", label: "Take-profit (% up from entry)", why: "Locks in a gain.", def: 4.0, email: "0.5 to 50" },
    { key: "window_end_date", label: "Last pilot day (US Eastern)", why: "Everything is sold by this day's close. Not changeable by email.", def: "2026-12-18" },
    { key: "last_buy_utc_on_window_end", label: "No new buys after (UTC) on the last day", why: "Lets each trade finish before the close.", def: "19:30" },
  ] },
  { title: "Safety and pause", items: [
    { key: "trading_paused", label: "Trading paused", why: "Halt switch: stops new buys, exits still run.", def: false, email: "true or false" },
    { key: "drawdown_halt_pct", label: "Stop new buys if equity is this far under start (%)", why: "Assumed 5%: the lagging kill criterion.", def: 5.0 },
    { key: "starting_equity", label: "Starting paper equity ($)", why: "The baseline for return.", def: 100000.0 },
  ] },
  { title: "AI budget and pacing", items: [
    { key: "ai_daily_request_budget", label: "Daily AI request budget", why: "ASSUMED Gemini free-tier limit, one total for all keys. Not verified.", def: 250 },
    { key: "ai_alert_pct", label: "Alert at (% of budget)", why: "Burn meter turns amber and the report says so.", def: 70.0 },
    { key: "ai_kill_pct", label: "Kill-switch at (% of budget)", why: "Stops new AI calls and new buys; exits still run.", def: 100.0 },
    { key: "ai_reserve_pct", label: "Budget held back from judging (%)", why: "So the kill-switch does not trip mid-session.", def: 10.0 },
    { key: "max_judgements_per_run", label: "Most events judged per run", why: "A ceiling; the real number is paced by the budget left.", def: 12 },
    { key: "run_interval_minutes", label: "Assumed minutes between trade runs", why: "The code prefers the cadence it actually observes.", def: 10 },
  ] },
  { title: "Reports", items: [
    { key: "report_detail", label: "Evening report detail", why: "short or detailed.", def: "short", email: "short or detailed" },
  ] },
];

// Fixed in code on purpose: no email and no dashboard control can change these.
export const FIXED: { label: string; value: string }[] = [
  { label: "Score weights", value: "Catalyst 30%, surprise 20%, freshness 15%, not priced in 15%, source trust 10%, liquidity 10%. Code adds them up, never the AI." },
  { label: "Source trust start", value: "SEC filing 0.9, company press release 0.8, newswire 0.6, other feed 0.4." },
  { label: "Source trust learning", value: "After each closed trade: +1 if it made more than 0.5%, −1 if it lost more than 0.5%. About 20% step, kept between 0.2 and 1.0." },
  { label: "Confidence needed", value: "0.55 plus 0.25 for every 1.0 the source trust is under 0.9, kept between 0.5 and 0.8." },
  { label: "Paper only", value: "Orders go only to the Alpaca paper address. No setting or email can change that." },
  { label: "Needs a link and a reason", value: "A buy needs a written reason and an article-level news link (never a category or listing page)." },
  { label: "Who may change rules", value: "Only squad_1@pg27.mesaschool.co with passing sender authentication, and only the rules marked below." },
];

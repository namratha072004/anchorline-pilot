import { sql, num } from "./db";

export const TARGET = 20;

export async function portfolio() {
  const q = sql();
  const snaps = await q`SELECT captured_at, equity, cash, positions_value FROM portfolio_snapshots ORDER BY captured_at`;
  const rules = await q`SELECT DISTINCT ON (key) key, value FROM rules ORDER BY key, id DESC`;
  const r: any = Object.fromEntries(rules.map((x: any) => [x.key, x.value]));
  const start = num(r.starting_equity ?? 100000);
  const last = snaps[snaps.length - 1];
  const equity = last ? num(last.equity) : start;
  return { snaps, start, equity, cash: last ? num(last.cash) : start, ret: equity - start, retPct: ((equity - start) / start) * 100, rules: r, updated: last?.captured_at ?? null };
}

export async function trades() {
  return await sql()`
    SELECT t.id, t.ticker, t.qty, t.entry_price, t.entry_at, t.exit_price, t.exit_at, t.exit_reason, t.pnl_pct, t.pnl_usd, t.exit_due_date, t.status,
           d.reason, d.source_url, d.score_total, d.score_parts, d.confidence, s.name AS source
    FROM trades t LEFT JOIN decisions d ON d.id = t.decision_id LEFT JOIN sources s ON s.id = t.source_id ORDER BY t.id DESC`;
}

export async function openPositions() {
  return await sql()`
    SELECT t.ticker, t.qty, t.entry_price, t.exit_due_date,
      (SELECT trading_day_count FROM positions_snapshot p WHERE p.ticker = t.ticker ORDER BY id DESC LIMIT 1) AS days,
      (SELECT market_value FROM positions_snapshot p WHERE p.ticker = t.ticker ORDER BY id DESC LIMIT 1) AS market_value
    FROM trades t WHERE t.status = 'open' ORDER BY t.id`;
}

export async function recentDecisions() {
  return await sql()`
    SELECT d.created_at, e.ticker, e.headline, d.action, d.score_total, d.reason, d.gate_result, d.source_url
    FROM decisions d JOIN news_events e ON e.id = d.event_id ORDER BY d.id DESC LIMIT 15`;
}

export async function trust() {
  const q = sql();
  const cur = await q`SELECT id, name, tier, trust_score, trades_count FROM sources ORDER BY trust_score DESC`;
  const log = await q`SELECT l.source_id, l.signal, l.old_trust, l.new_trust, l.trade_id, l.created_at, t.ticker, t.pnl_pct
                      FROM source_trust_log l JOIN trades t ON t.id = l.trade_id ORDER BY l.id`;
  return { cur, log };
}

export async function emails() {
  // Privacy: the dashboard is public, so mail from anyone other than squad_1 shows only "other sender": no address, no domain, no subject, no auth header.
  return await sql()`SELECT received_at,
      CASE WHEN lower(from_addr) = 'squad_1@pg27.mesaschool.co' THEN from_addr ELSE 'other sender' END AS from_addr,
      CASE WHEN lower(from_addr) = 'squad_1@pg27.mesaschool.co' THEN subject ELSE '(hidden)' END AS subject,
      CASE WHEN lower(from_addr) = 'squad_1@pg27.mesaschool.co' THEN auth_result ELSE '(hidden)' END AS auth_result,
      acted_on, action_taken, reason FROM emails_log ORDER BY id DESC LIMIT 20`;
}

export async function ruleHistory() {
  return await sql()`SELECT key, value, changed_by, changed_at FROM rules WHERE changed_by <> 'system-default' ORDER BY id DESC LIMIT 20`;
}

export async function runs() {
  return await sql()`SELECT kind, started_at, finished_at, ok, error, notes FROM runs ORDER BY id DESC LIMIT 30`;
}

export async function aiCost() {
  const q = sql();
  const [today] = await q`SELECT count(*)::int AS calls, count(*) FILTER (WHERE ok)::int AS ok_calls, coalesce(sum(input_tokens),0)::int AS tin,
      coalesce(sum(output_tokens),0)::int AS tout, coalesce(sum(est_cost_usd),0)::float AS cost
      FROM ai_calls WHERE created_at >= date_trunc('day', now() AT TIME ZONE 'UTC')`;
  const [month] = await q`SELECT coalesce(sum(est_cost_usd),0)::float AS cost, count(*)::int AS calls FROM ai_calls WHERE created_at >= date_trunc('month', now() AT TIME ZONE 'UTC')`;
  const days = await q`SELECT to_char(created_at::date,'DD Mon') AS day, count(*)::int AS calls, coalesce(sum(input_tokens+output_tokens),0)::int AS tokens, coalesce(sum(est_cost_usd),0)::float AS cost
      FROM ai_calls GROUP BY created_at::date ORDER BY created_at::date DESC LIMIT 7`;
  const rules = await q`SELECT DISTINCT ON (key) key, value FROM rules WHERE key IN ('ai_daily_request_budget','ai_alert_pct','ai_kill_pct') ORDER BY key, id DESC`;
  const r: any = Object.fromEntries(rules.map((x: any) => [x.key, num(x.value)]));
  const budget = r.ai_daily_request_budget || 250;
  const burn = (today.calls / budget) * 100;
  return { today, month, days, budget, alertPct: r.ai_alert_pct ?? 70, killPct: r.ai_kill_pct ?? 100, burn };
}

export async function family(slug: string) {
  const q = sql();
  const rows = await q`SELECT family_name, share_pct FROM family_shares ORDER BY id`;
  const idx = slug === "demo" ? 0 : Math.max(0, rows.findIndex((r: any) => r.family_name.toLowerCase().replace(/\s+/g, "-") === slug));
  return { fam: rows[idx], count: rows.length };
}

// Latest stored value per rule, plus who last changed it (system-default = never changed).
export async function settings() {
  return await sql()`SELECT DISTINCT ON (key) key, value, changed_by, changed_at FROM rules ORDER BY key, id DESC`;
}

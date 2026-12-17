import { Card, Stat, Meter, LineChart, Empty } from "@/components/ui";
import Hero from "@/components/Hero";
import Toc from "@/components/Toc";
import { portfolio, trades, openPositions, trust, emails, ruleHistory, runs, aiCost, recentDecisions, TARGET } from "@/lib/data";
import { money, pct, when, num } from "@/lib/db";

export const dynamic = "force-dynamic";
export const revalidate = 0;

export default async function Karthik() {
  const [p, tr, open, tru, em, rh, rn, ai, dec] = await Promise.all([portfolio(), trades(), openPositions(), trust(), emails(), ruleHistory(), runs(), aiCost(), recentDecisions()]);
  const closed = tr.filter((t: any) => t.status === "closed");
  const lastRun = rn[0];
  const failed = rn.filter((r: any) => r.ok === false);
  const points = p.snaps.map((s: any) => ({ t: new Date(s.captured_at).getTime(), v: num(s.equity) }));
  const halted = p.rules.trading_paused === true;
  const dd = ((p.start - p.equity) / p.start) * 100;

  return (
    <>
      <Hero eyebrow="For Karthik · Investment desk" title="The full record" lede="Every trade, why it was made and the news behind it, what it cost to run each day, your emails and rule changes, and what the system learned." />
      <div className={"banner " + (lastRun?.ok === false ? "bad" : "")}>
        <b>Status:</b> last run <b>{lastRun ? lastRun.kind : "none yet"}</b> at {when(lastRun?.started_at)} {lastRun ? (lastRun.ok ? "(ok)" : "(FAILED: " + (lastRun.error || "see run history") + ")") : ""}.
        {" "}Last portfolio snapshot: {when(p.updated)}.
        {halted && <> <b className="warn">Trading is PAUSED by a rule.</b></>}
        {dd >= num(p.rules.drawdown_halt_pct ?? 5) && <> <b className="bad">Drawdown halt reached: no new buys.</b></>}
        {ai.burn >= ai.killPct && <> <b className="bad">AI kill-switch tripped: no new AI calls.</b></>}
      </div>

      <div className="grid">
        <Stat feature label="Portfolio value" value={money(p.equity)} sub={`cash ${money(p.cash)}`} />
        <Stat label="Return vs $100,000" value={`${money(p.ret)} (${pct(p.retPct)})`} tone={p.ret >= 0 ? "good" : "bad"} sub="do-nothing benchmark = $0" />
        <Stat label="Completed trades" value={`${closed.length} / ${TARGET}`} sub="quiet days allowed; buy bar 7.0, two owner-approved narrow exceptions" />
        <Stat label="Open positions" value={String(open.length)} sub={`cap ${p.rules.position_max_pct ?? 10}% per stock, sold within ${p.rules.hold_days ?? 3} trading days`} />
      </div>

      <div className="withtoc">
        <Toc items={[
        { id: "portfolio-value-over-time", label: "Portfolio value" },
        { id: "every-trade", label: "Every trade" },
        { id: "open-positions", label: "Open positions" },
        { id: "recent-decisions-including-skips", label: "Recent decisions" },
        { id: "source-trust", label: "Source trust" },
        { id: "daily-ai-cost", label: "Daily AI cost" },
        { id: "emails-seen-and-what-was-done", label: "Emails and rules" },
        { id: "run-history", label: "Run history" },
      ]} />
        <div className="sections">
      <Card title="Portfolio value over time"><LineChart points={points} base={p.start} /></Card>

      <Card title="Every trade" note="Reason, score parts and the news link behind each trade. Click the link to check it.">
        {tr.length === 0 ? <Empty>No trades yet. Quiet days are allowed: a trade without a good reason is worse than no trade. See “Recent decisions” below for why.</Empty> : (
          <table><thead><tr><th>Ticker</th><th>Bought</th><th>Sold</th><th>P&amp;L</th><th>Why (checkable)</th><th>News</th></tr></thead><tbody>
            {tr.map((t: any) => (
              <tr key={t.id}>
                <td><b>{t.ticker}</b><div className="muted small">{t.source}</div></td>
                <td>{num(t.qty)} @ {money(t.entry_price)}<div className="muted small">{when(t.entry_at)}</div></td>
                <td>{t.status === "closed" ? <>{money(t.exit_price)}<div className="muted small">{when(t.exit_at)}<br />{t.exit_reason}</div></> : <span className="chip">open, sell by {String(t.exit_due_date).slice(0, 10)}</span>}</td>
                <td className={num(t.pnl_usd) >= 0 ? "good" : "bad"}>{t.status === "closed" ? <>{pct(t.pnl_pct)}<div className="small">{money(t.pnl_usd)}</div></> : "-"}</td>
                <td style={{ maxWidth: 380 }}>{t.reason}
                  <details><summary>score {num(t.score_total).toFixed(1)}/10, confidence {num(t.confidence).toFixed(2)}</summary>
                    <div className="small">{t.score_parts?.scores && Object.entries(t.score_parts.scores).map(([k, v]: any) => <div key={k}>{k}: {num(v).toFixed(1)}</div>)}
                      {t.score_parts?.why && <div className="muted">catalyst: {t.score_parts.why.catalyst}<br />surprise: {t.score_parts.why.surprise}</div>}</div></details></td>
                <td>{t.source_url ? <a href={t.source_url} target="_blank" rel="noopener noreferrer">source link</a> : "-"}</td>
              </tr>))}
          </tbody></table>)}
      </Card>

      <Card title="Open positions">
        {open.length === 0 ? <Empty>No open positions.</Empty> : (
          <table><thead><tr><th>Ticker</th><th>Qty</th><th>Entry</th><th>Trading day</th><th>Must sell by</th><th>Value</th></tr></thead><tbody>
            {open.map((o: any) => <tr key={o.ticker}><td><b>{o.ticker}</b></td><td>{num(o.qty)}</td><td>{money(o.entry_price)}</td><td>{o.days ?? 0}</td><td>{String(o.exit_due_date).slice(0, 10)}</td><td>{money(o.market_value)}</td></tr>)}
          </tbody></table>)}
      </Card>

      <Card title="Recent decisions (including skips)" note="Why the system did NOT trade is as important as why it did.">
        {dec.length === 0 ? <Empty>No news has reached the AI judge yet.</Empty> : (
          <table><thead><tr><th>When</th><th>Ticker</th><th>Action</th><th>Score</th><th>Reason / gate</th></tr></thead><tbody>
            {dec.map((d: any, i: number) => <tr key={i}><td>{when(d.created_at)}</td><td><b>{d.ticker}</b></td><td><span className="chip">{d.action}</span></td><td>{d.score_total == null ? "-" : num(d.score_total).toFixed(1)}</td>
              <td>{String(d.reason || "").slice(0, 220)} <a href={d.source_url} target="_blank" rel="noopener noreferrer">link</a>{d.gate_result && d.gate_result !== "n/a" && <div className="muted small">gate: {d.gate_result}</div>}</td></tr>)}
          </tbody></table>)}
      </Card>

      <Card title="Source trust" note="Starts at 0.9 SEC, 0.8 press, 0.6 newswire, 0.4 other feed. After each closed trade it moves by a small smoothed step (win +, loss −), clamped 0.2 to 1.0.">
        <table><thead><tr><th>Source</th><th>Tier</th><th>Trust now</th><th>Closed trades</th></tr></thead><tbody>
          {tru.cur.map((s: any) => <tr key={s.id}><td>{s.name}</td><td>{s.tier}</td><td><b>{num(s.trust_score).toFixed(3)}</b></td><td>{s.trades_count}</td></tr>)}
        </tbody></table>
        <h2 style={{ marginTop: 16 }}>Why trust moved</h2>
        {tru.log.length === 0 ? <Empty>No trust changes yet: trust moves only after a trade closes.</Empty> : (
          <table><thead><tr><th>When</th><th>Source</th><th>Trade</th><th>Result</th><th>Trust</th></tr></thead><tbody>
            {[...tru.log].reverse().map((l: any, i: number) => <tr key={i}><td>{when(l.created_at)}</td><td>{tru.cur.find((s: any) => s.id === l.source_id)?.name}</td><td>#{l.trade_id} {l.ticker}</td><td>{pct(l.pnl_pct)} ({l.signal > 0 ? "win" : l.signal < 0 ? "loss" : "flat"})</td><td>{num(l.old_trust).toFixed(3)} → {num(l.new_trust).toFixed(3)}</td></tr>)}
          </tbody></table>)}
      </Card>

      <Card title="Daily AI cost" note="Free tier: real cost is $0. Cost shown is an ESTIMATE at assumed paid Gemini Flash prices (see docs/COST.md).">
        <div className="grid">
          <Stat label="Calls today" value={`${ai.today.calls} / ${ai.budget}`} sub={`${ai.today.ok_calls} ok`} />
          <Stat label="Tokens today" value={(ai.today.tin + ai.today.tout).toLocaleString()} sub={`${ai.today.tin.toLocaleString()} in, ${ai.today.tout.toLocaleString()} out`} />
          <Stat label="Estimated cost today" value={`$${ai.today.cost.toFixed(4)}`} sub="estimate, not billed" />
          <Stat label="Estimated cost this month" value={`$${ai.month.cost.toFixed(4)}`} sub={`${ai.month.calls} calls`} />
        </div>
        <Meter pct={ai.burn} alert={ai.alertPct} kill={ai.killPct} label={`Burn meter: ${ai.burn.toFixed(1)}% of the daily request budget. Alert at ${ai.alertPct}%, kill-switch (no new AI calls, no new buys) at ${ai.killPct}%.`} />
        {ai.days.length > 0 && <table style={{ marginTop: 12 }}><thead><tr><th>Day</th><th>Calls</th><th>Tokens</th><th>Est. cost</th></tr></thead><tbody>{ai.days.map((d: any) => <tr key={d.day}><td>{d.day}</td><td>{d.calls}</td><td>{d.tokens.toLocaleString()}</td><td>${d.cost.toFixed(4)}</td></tr>)}</tbody></table>}
      </Card>

      <Card title="Emails seen and what was done" note="Only squad_1@pg27.mesaschool.co with passing authentication can change rules. Other mail: headers logged, body never read.">
        {em.length === 0 ? <Empty>No emails seen yet.</Empty> : (
          <table><thead><tr><th>Received</th><th>From</th><th>Subject</th><th>Auth</th><th>What was done</th></tr></thead><tbody>
            {em.map((e: any, i: number) => <tr key={i}><td>{when(e.received_at)}</td><td>{e.from_addr}</td><td>{e.subject}</td><td className="small">{e.auth_result}</td><td><span className={"chip " + (e.acted_on ? "ok" : "")}>{e.action_taken}</span><div className="small muted">{e.reason}</div></td></tr>)}
          </tbody></table>)}
        {rh.length > 0 && <><h2 style={{ marginTop: 16 }}>Rule changes (versioned)</h2><table><tbody>{rh.map((r: any, i: number) => <tr key={i}><td>{when(r.changed_at)}</td><td>{r.key}</td><td>{JSON.stringify(r.value)}</td><td className="muted">{r.changed_by}</td></tr>)}</tbody></table></>}
      </Card>

      <Card title="Run history" note={`${failed.length} failed run(s) in the last ${rn.length}. Failures are never silent: they also appear in the evening email.`}>
        <table><thead><tr><th>When</th><th>Job</th><th>Result</th><th>Notes</th></tr></thead><tbody>
          {rn.map((r: any, i: number) => <tr key={i}><td>{when(r.started_at)}</td><td>{r.kind}</td><td><span className={"chip " + (r.ok ? "ok" : "fail")}>{r.ok === null ? "running" : r.ok ? "ok" : "FAILED"}</span></td>
            <td className="small">{r.error ? <b className="bad">{r.error}</b> : null}<div className="muted">{String(r.notes || "").split("\n").slice(0, 3).join(" · ")}</div></td></tr>)}
        </tbody></table>
      </Card>
        </div>
      </div>
    </>
  );
}

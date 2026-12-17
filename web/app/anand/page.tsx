import { Card, Stat } from "@/components/ui";
import Hero from "@/components/Hero";
import { portfolio, trades, openPositions, TARGET } from "@/lib/data";
import { money, pct, when, num } from "@/lib/db";

export const dynamic = "force-dynamic";
export const revalidate = 0;

export default async function Anand() {
  const [p, tr, open] = await Promise.all([portfolio(), trades(), openPositions()]);
  const closed = tr.filter((t: any) => t.status === "closed");
  const wins = closed.filter((t: any) => num(t.pnl_usd) > 0).length;
  const best = [...closed].sort((a: any, b: any) => num(b.pnl_usd) - num(a.pnl_usd))[0];
  const worst = [...closed].sort((a: any, b: any) => num(a.pnl_usd) - num(b.pnl_usd))[0];
  const winRate = closed.length ? (wins / closed.length) * 100 : null;
  const summary =
    `The $100,000 practice portfolio is now worth ${money(p.equity)}, which is ${money(p.ret)} (${pct(p.retPct)}) ${p.ret >= 0 ? "above" : "below"} where it started. ` +
    (closed.length === 0
      ? `No trade has been completed yet. The system only buys when a specific news event gives a good reason, and it never puts more than ${p.rules.position_max_pct ?? 10}% in one stock, so quiet days are normal. `
      : `${closed.length} ${closed.length === 1 ? "trade is" : "trades are"} complete and ${wins} of them made money${winRate !== null ? ` (${winRate.toFixed(0)}%)` : ""}. `) +
    (closed.length < TARGET ? `The pilot target is ${TARGET} completed trades; the system keeps its 7.0 buy bar, with two narrow exceptions the owner approved on 17 Dec (deal events from 6.5, and small 2% buys from 6.0), and it will not lower it further just to reach the target. ` : `The pilot target of ${TARGET} completed trades has been reached. `) +
    `${open.length} position(s) are open right now and each is sold within ${p.rules.hold_days ?? 3} trading days. The money is practice money; nothing here is investment advice.`;
  return (
    <>
      <Hero eyebrow="For Mr Anand · Overall summary" title="How the pilot is doing" lede="Mon 14 Dec to Fri 18 Dec. $100,000 of pretend money at real US prices; every purchase is made because of a specific, linked news event." />
      <p style={{ fontSize: 17 }}>{summary}</p>
      <div className="grid">
        <Stat feature label="Return" value={`${money(p.ret)}`} sub={pct(p.retPct)} tone={p.ret >= 0 ? "good" : "bad"} />
        <Stat label="Portfolio value" value={money(p.equity)} sub={`updated ${when(p.updated)}`} />
        <Stat label="Win rate" value={winRate === null ? "n/a yet" : `${winRate.toFixed(0)}%`} sub={`${wins} of ${closed.length} completed`} />
        <Stat label="Completed trades" value={`${closed.length} / ${TARGET}`} />
      </div>
      <Card title="Progress to the 20-trade target"><div className="bar"><div style={{ width: `${Math.min(100, (closed.length / TARGET) * 100)}%` }} /></div></Card>
      <div className="grid">
        <Card title="Best trade">{best ? <p><b>{best.ticker}</b> {pct(best.pnl_pct)} ({money(best.pnl_usd)})</p> : <p className="muted">No completed trades yet.</p>}</Card>
        <Card title="Worst trade">{worst ? <p><b>{worst.ticker}</b> {pct(worst.pnl_pct)} ({money(worst.pnl_usd)})</p> : <p className="muted">No completed trades yet.</p>}</Card>
      </div>
      <Card title="Why not everything in the hottest stock?"><p>Putting everything into one stock could lose the whole portfolio on one bad call. The committee's rule is a 10% cap per stock, a 3-day maximum hold, and a stop-loss, so no single mistake can do serious damage.</p></Card>
    </>
  );
}

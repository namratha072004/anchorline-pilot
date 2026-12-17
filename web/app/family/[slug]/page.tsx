import { Card, Stat, Empty } from "@/components/ui";
import Hero from "@/components/Hero";
import { portfolio, trades, family } from "@/lib/data";
import { money, pct, when, num } from "@/lib/db";

export const dynamic = "force-dynamic";
export const revalidate = 0;

export default async function Family({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const [p, tr, f] = await Promise.all([portfolio(), trades(), family(slug)]);
  const share = num(f.fam.share_pct) / 100;
  const myValue = p.equity * share, myPnl = p.ret * share, myStart = p.start * share;
  return (
    <>
      <Hero eyebrow={`For ${f.fam.family_name}'s point of contact`} title={`${f.fam.family_name}: your share`} lede={`This family holds ${num(f.fam.share_pct).toFixed(2)}% of the pilot portfolio (assumed equal 1/${f.count} share per family; the case does not say), so every gain or loss is shared in that proportion. Paper money only.`} />
      <div className="grid">
        <Stat feature label="Your share of the value" value={money(myValue)} sub={`started at ${money(myStart)}`} />
        <Stat label="Your profit or loss" value={`${money(myPnl)} (${pct(p.retPct)})`} tone={myPnl >= 0 ? "good" : "bad"} />
        <Stat label="Whole portfolio" value={money(p.equity)} sub={`updated ${when(p.updated)}`} />
      </div>
      <Card title="Trades made for your share" note="Each line is your slice of a whole-portfolio trade.">
        {tr.length === 0 ? <Empty>No trades yet. The system only trades when a news event gives a good reason, so quiet days are normal.</Empty> : (
          <table><thead><tr><th>Stock</th><th>Status</th><th>Result</th><th>Your slice</th></tr></thead><tbody>
            {tr.map((t: any) => <tr key={t.id}><td><b>{t.ticker}</b><div className="muted small">{when(t.entry_at)}</div></td><td>{t.status === "closed" ? "sold" : "held"}</td>
              <td className={num(t.pnl_usd) >= 0 ? "good" : "bad"}>{t.status === "closed" ? pct(t.pnl_pct) : "-"}</td><td>{t.status === "closed" ? money(num(t.pnl_usd) * share) : "-"}</td></tr>)}
          </tbody></table>)}
      </Card>
    </>
  );
}

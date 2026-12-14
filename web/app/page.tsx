import Link from "next/link";
import { Card } from "@/components/ui";

export default function Home() {
  return (
    <>
      <h1>Anchorline Capital: news-driven paper-trading pilot</h1>
      <p className="muted">An AI reads public news and trades a $100,000 Alpaca PAPER account on its own, under hard safety rules. Pick your view.</p>
      <div className="grid">
        <Card title="Karthik (investment head)"><p>Every trade, its reason and news link, source trust, emails, daily AI cost, run history.</p><Link href="/karthik">Open →</Link></Card>
        <Card title="Client family"><p>One representative family: its share of the portfolio and its slice of the profit or loss.</p><Link href="/family/demo">Open →</Link></Card>
        <Card title="Mr Anand (owner)"><p>Overall return, win rate, completed trades against the target of 20.</p><Link href="/anand">Open →</Link></Card>
      </div>
    </>
  );
}

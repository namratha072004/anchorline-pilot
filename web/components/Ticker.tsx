import { recentDecisions } from "@/lib/data";

// Slim strip of the latest decisions (including skips): why the system did NOT trade matters as much as why it did.
export default async function Ticker() {
  let rows: any[] = [];
  try { rows = await recentDecisions(); } catch (e) { return null; }
  if (!rows.length) return null;
  const items = rows.slice(0, 12).map((r: any, i: number) => (
    <span className="tick" key={i}>
      <b>{r.ticker}</b>
      <span className={"tag " + (r.action === "buy" ? "buy" : "")}>{r.action === "buy" ? "bought" : "passed"}</span>
      <span className="hl">{r.headline}</span>
    </span>
  ));
  return (
    <div className="ticker" aria-label="Latest decisions">
      <div className="ticker-label">Latest decisions</div>
      <div className="ticker-track"><div className="ticker-move">{items}{items}</div></div>
    </div>
  );
}

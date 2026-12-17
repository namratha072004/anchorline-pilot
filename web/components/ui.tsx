import React from "react";

export const slug = (t?: string) => (t || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

// Heading and one-line description sit above the card box (reads like a report section); `id` feeds the "On this page" list.
export function Card({ title, children, note }: { title?: string; children: React.ReactNode; note?: string }) {
  return (
    <section className="sec" id={slug(title) || undefined}>
      {title && <h2>{title}</h2>}
      {note && <p className="muted small secnote">{note}</p>}
      <div className="card">{children}</div>
    </section>
  );
}

export function Stat({ label, value, sub, tone, feature }: { label: string; value: string; sub?: string; tone?: "good" | "bad"; feature?: boolean }) {
  return (
    <div className={"stat" + (feature ? " feature" : "")}>
      <div className="muted small">{label}</div>
      <div className={"big " + (tone || "")}>{value}</div>
      {sub && <div className="muted small">{sub}</div>}
    </div>
  );
}

export function Meter({ pct, alert, kill, label }: { pct: number; alert: number; kill: number; label: string }) {
  const w = Math.min(100, Math.max(0, (pct / kill) * 100));
  const tone = pct >= kill ? "bad" : pct >= alert ? "warn" : "good";
  return (
    <div>
      <div className="meter" role="img" aria-label={label}>
        <div className={"fill " + tone} style={{ width: `${w}%` }} />
        <div className="mark" style={{ left: `${(alert / kill) * 100}%` }} title={`alert at ${alert}%`} />
      </div>
      <div className="muted small">{label}</div>
    </div>
  );
}

// Dependency-free SVG line chart, rendered on the server.
export function LineChart({ points, height = 180, base }: { points: { t: number; v: number }[]; height?: number; base?: number }) {
  if (points.length < 2) return <p className="muted">Not enough data yet: the chart appears after the first snapshots.</p>;
  const W = 800, H = height, P = 28;
  const xs = points.map((p) => p.t), ys = points.map((p) => p.v).concat(base ? [base] : []);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const pad = (y1 - y0) * 0.1 || 1;
  const X = (t: number) => P + ((t - x0) / (x1 - x0 || 1)) * (W - 2 * P);
  const Y = (v: number) => H - P - ((v - (y0 - pad)) / (y1 - y0 + 2 * pad)) * (H - 2 * P);
  const d = points.map((p, i) => `${i ? "L" : "M"}${X(p.t).toFixed(1)},${Y(p.v).toFixed(1)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label="line chart">
      {base !== undefined && <line x1={P} x2={W - P} y1={Y(base)} y2={Y(base)} className="baseline" />}
      <path d={d} className="line" fill="none" />
      <text x={P} y={14} className="axis">{y1.toLocaleString("en-US", { maximumFractionDigits: 0 })}</text>
      <text x={P} y={H - 6} className="axis">{y0.toLocaleString("en-US", { maximumFractionDigits: 0 })}</text>
    </svg>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="muted">{children}</p>;
}

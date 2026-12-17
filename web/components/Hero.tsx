import React from "react";

const DAYS = ["Mon 14", "Tue 15", "Wed 16", "Thu 17", "Fri 18"];
const START = Date.parse("2026-12-14");

function nowEt() {
  const f = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", weekday: "short", hour: "2-digit", minute: "2-digit", hour12: false, year: "numeric", month: "2-digit", day: "2-digit" });
  const p: any = Object.fromEntries(f.formatToParts(new Date()).map((x) => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, wd: p.weekday as string, mins: (Number(p.hour) % 24) * 60 + Number(p.minute) };
}

// Regular US session, 9:30 to 16:00 Eastern, weekdays. (No US holiday falls inside 14-18 Dec 2026.)
export function marketStatus() {
  const t = nowEt();
  const open = !["Sat", "Sun"].includes(t.wd) && t.mins >= 570 && t.mins < 960;
  const dayNo = Math.round((Date.parse(t.date) - START) / 86400000) + 1;
  return { open, dayNo };
}

export default function Hero({ eyebrow, title, lede }: { eyebrow: string; title: string; lede: React.ReactNode }) {
  const { open, dayNo } = marketStatus();
  return (
    <div className="hero">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        <p className="lede">{lede}</p>
      </div>
      <div className="pilotbox">
        <div className="mkt"><span className={"dot " + (open ? "on" : "")} aria-hidden /> <b>US market {open ? "open" : "closed"}</b></div>
        <div className="muted small" style={{ marginTop: 2 }}>Trading hours 8:00 pm to 2:30 am IST</div>
        <div className="days">{DAYS.map((d, i) => <div key={d} className={"day " + (i + 1 === dayNo ? "now" : i + 1 < dayNo ? "done" : "")}><small>Day {i + 1}</small>{d}</div>)}</div>
        <div className="muted small">{dayNo < 1 ? "Pilot starts Mon 14 Dec." : dayNo > 5 ? "Pilot window is over." : <>Pilot live: day <b>{dayNo} of 5</b>. Runs on its own on a timer during US hours.</>}</div>
      </div>
    </div>
  );
}

import { neon } from "@neondatabase/serverless";

// Server-only. The connection string never reaches the browser: only server components import this file.
export function sql() {
  const url = process.env.DATABASE_URL;
  if (!url) throw new Error("DATABASE_URL is not set on the server");
  return neon(url);
}

export const num = (v: any) => (v === null || v === undefined ? 0 : Number(v));
export const money = (v: any) =>
  num(v).toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 2 });
export const pct = (v: any, d = 2) => `${num(v) >= 0 ? "+" : ""}${num(v).toFixed(d)}%`;
export const when = (v: any) =>
  v ? new Date(v).toLocaleString("en-GB", { timeZone: "Asia/Kolkata", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) + " IST" : "-";

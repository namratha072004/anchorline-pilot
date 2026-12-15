"""Evening report to Karthik: plain text, honest on quiet days. Built from the database, so it cannot drift from what happened."""
from __future__ import annotations
from datetime import datetime, timezone, timedelta
from .config import report_recipient
from .db import q, one
from .rules import get_rules
from .cost import ai_status
from .emailer import send_mail, MailError

TARGET_TRADES = 20


def build_report(conn, alpaca, rules, now=None):
    now = now or datetime.now(timezone.utc)
    last = one(conn, "SELECT max(sent_at) AS t FROM daily_reports WHERE ok")["t"] or (now - timedelta(hours=26))
    since = min(last, now - timedelta(hours=4)) if last else now - timedelta(hours=26)
    acct = alpaca.account()
    equity, cash = float(acct["equity"]), float(acct["cash"])
    start = rules["starting_equity"]
    L = []
    L.append(f"Anchorline pilot: evening report for {now.astimezone(timezone(timedelta(hours=5, minutes=30))).strftime('%a %d %b %Y')} (before the US open)")
    L.append("Paper money only. Learning exercise, not investment advice.\n")
    L.append(f"Portfolio value: ${equity:,.2f}  |  cash: ${cash:,.2f}  |  vs $100,000 start: {equity - start:+,.2f} ({(equity - start) / start * 100:+.2f}%)")

    opened = q(conn, "SELECT t.*, d.reason, d.source_url, d.score_total FROM trades t JOIN decisions d ON d.id=t.decision_id WHERE t.entry_at > %s ORDER BY t.entry_at", (since,))
    closed = q(conn, "SELECT t.*, d.reason, d.source_url FROM trades t JOIN decisions d ON d.id=t.decision_id WHERE t.exit_at > %s ORDER BY t.exit_at", (since,))
    L.append("\nBOUGHT since the last report:")
    L += [f"- {t['ticker']}: {t['qty']:g} sh @ ${t['entry_price']:.2f} (score {t['score_total']:.1f}). Why: {t['reason']}\n  News: {t['source_url']}" for t in opened] or ["- nothing"]
    L.append("\nSOLD since the last report:")
    L += [f"- {t['ticker']}: @ ${t['exit_price']:.2f}, P&L {t['pnl_pct']:+.2f}% (${t['pnl_usd']:+,.2f}). Exit reason: {t['exit_reason']}" for t in closed] or ["- nothing"]

    openp = q(conn, "SELECT t.*, (SELECT trading_day_count FROM positions_snapshot p WHERE p.ticker=t.ticker ORDER BY id DESC LIMIT 1) AS days FROM trades t WHERE t.status='open' ORDER BY t.id")
    L.append("\nOPEN positions (must be sold by the due date):")
    L += [f"- {t['ticker']}: {t['qty']:g} sh, entry ${t['entry_price']:.2f}, day {t['days'] or 0}, sell by {t['exit_due_date']}" for t in openp] or ["- none"]

    n_closed = one(conn, "SELECT count(*) AS n FROM trades WHERE status='closed'")["n"]
    wins = one(conn, "SELECT count(*) AS n FROM trades WHERE status='closed' AND pnl_usd > 0")["n"]
    L.append(f"\nCompleted trades: {n_closed} of the {TARGET_TRADES} target ({wins} winners)." + (" Under target: the system does not lower its quality bar to hit a number." if n_closed < TARGET_TRADES else ""))

    # ---- quiet-day explanation
    if not opened and not closed:
        L.append("\nNO TRADES because:")
        for r in why_no_trades(conn, since, rules):
            L.append(f"- {r}")

    # ---- emails
    em = q(conn, "SELECT * FROM emails_log WHERE reported=false ORDER BY id")
    L.append("\nEMAILS read since the last report:")
    from .inbox import sender_policy
    mine = [e for e in em if sender_policy(e["from_addr"])]
    others = [e for e in em if e not in mine]
    for e in mine:
        who = e["from_addr"] if sender_policy(e["from_addr"])[1] == "squad_1" else "TEST SENDER (testing only)"
        L.append(f"- from {who}, \"{e['subject']}\": {e['action_taken']}. {e['reason']}")
    if others:
        # Privacy: the mailbox is a person's real inbox, and this report is shared. Other senders: count + domains only, never subjects.
        doms = {}
        for e in others:
            d = (e["from_addr"] or "?").split("@")[-1]
            doms[d] = doms.get(d, 0) + 1
        top = ", ".join(f"{d} ({n})" for d, n in sorted(doms.items(), key=lambda x: -x[1])[:6])
        L.append(f"- {len(others)} email(s) from other senders were ignored (headers only, bodies never read): {top}")
    if not em:
        L.append("- none")
    cur = {k: rules[k] for k in ("position_max_pct", "hold_days", "buy_threshold", "stop_loss_pct", "take_profit_pct", "trading_paused")}
    L.append("Current rules: " + ", ".join(f"{k}={v}" for k, v in cur.items()))

    # ---- failures + cost
    bad = q(conn, "SELECT kind, started_at, error FROM runs WHERE ok=false AND started_at > %s ORDER BY id DESC LIMIT 8", (since,))
    notes = q(conn, "SELECT kind, notes FROM runs WHERE started_at > %s AND notes ~ '(ERROR|FAILED|UNAVAILABLE|NOT CONFIGURED|kill-switch|WARNING)' ORDER BY id DESC LIMIT 6", (since,))
    L.append("\nPROBLEMS:")
    L += [f"- run '{b['kind']}' failed at {b['started_at']:%H:%M} UTC: {b['error']}" for b in bad]
    for n in notes:
        L += [f"- [{n['kind']}] {ln}" for ln in n["notes"].splitlines() if any(k in ln for k in ("ERROR", "FAILED", "UNAVAILABLE", "NOT CONFIGURED", "kill-switch", "WARNING"))][:3]
    if not bad and not notes:
        L.append("- none")
    ai = ai_status(conn, rules)
    L.append(f"\nAI use today: {ai['calls_today']} calls ({ai['burn_pct']}% of the assumed daily budget), {ai['tokens_in'] + ai['tokens_out']:,} tokens, est. ${ai['est_cost_today']:.4f} (estimate at paid prices; real cost on the free tier is $0)." + (" AI KILL-SWITCH TRIPPED: no new AI calls." if ai["killed"] else ""))
    if rules["trading_paused"]:
        L.append("TRADING IS PAUSED by a rule.")
    ids = [e["id"] for e in em]
    return "\n".join(L), ids


def why_no_trades(conn, since, rules):
    out = []
    d = q(conn, "SELECT action, count(*) AS n FROM decisions WHERE created_at > %s GROUP BY action", (since,))
    total = sum(x["n"] for x in d)
    f = q(conn, "SELECT filter_reason, count(*) AS n FROM news_events WHERE seen_at > %s AND status='filtered' GROUP BY filter_reason ORDER BY n DESC LIMIT 4", (since,))
    n_ev = one(conn, "SELECT count(*) AS n FROM news_events WHERE seen_at > %s", (since,))["n"]
    out.append(f"{n_ev} news items were collected; {total} reached the AI judge.")
    out += [f"{x['n']} dropped by the code filter: {x['filter_reason']}" for x in f]
    sk = q(conn, "SELECT reason FROM decisions WHERE created_at > %s AND action='skip' ORDER BY score_total DESC NULLS LAST LIMIT 3", (since,))
    out += [f"best skipped idea: {s['reason'][:160]}" for s in sk]
    rej = q(conn, "SELECT gate_result FROM decisions WHERE created_at > %s AND gate_result LIKE 'rejected%%' LIMIT 3", (since,))
    out += [f"safety gate: {r['gate_result'][:160]}" for r in rej]
    runs = q(conn, "SELECT notes FROM runs WHERE started_at > %s AND notes ~ '(market closed|AI unavailable|kill-switch|NOT CONFIGURED)' ORDER BY id DESC LIMIT 3", (since,))
    for r in runs:
        out += [ln for ln in r["notes"].splitlines() if any(k in ln for k in ("market closed", "AI unavailable", "kill-switch", "NOT CONFIGURED"))][:1]
    if rules["trading_paused"]:
        out.append("trading is paused by a rule")
    out.append("Quiet days are allowed: a trade without a good reason is worse than no trade.")
    return out


def send_daily_report(conn, alpaca, ai, force=False):
    rules = get_rules(conn)
    today = datetime.now(timezone.utc).date()
    if not force and one(conn, "SELECT 1 AS x FROM daily_reports WHERE report_date=%s AND ok", (today,)):
        return "report already sent today (idempotent: not sent twice)"
    body, ids = build_report(conn, alpaca, rules)
    subject = f"Anchorline pilot report {today:%d %b %Y}"
    row = one(conn, "INSERT INTO daily_reports (report_date, subject, body, ok) VALUES (%s,%s,%s,false) RETURNING id", (today, subject, body))
    try:
        send_mail(subject, body)
    except MailError as e:
        q(conn, "UPDATE daily_reports SET body=%s WHERE id=%s", (body + f"\n\n[SEND FAILED: {e}]", row["id"]))
        raise
    q(conn, "UPDATE daily_reports SET ok=true, sent_at=now() WHERE id=%s", (row["id"],))
    if ids:
        q(conn, "UPDATE emails_log SET reported=true WHERE id = ANY(%s)", (ids,))
    return f"report sent to {report_recipient()}"

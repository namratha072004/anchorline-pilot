"""One trading cycle: exits -> news -> filter -> AI -> score -> safety gate -> Alpaca paper order -> log."""
from __future__ import annotations
import re
import math
from datetime import datetime, timezone, date, timedelta
from .alpaca import Alpaca, AlpacaError, shares_for
from .config import assert_paper
from .db import q, one, j
from .gemini import AIUnavailable
from .gate import gate_check, size_buy
from .judge import judge
from . import rubric, news
from .cost import ai_status


class Notes(list):
    def add(self, s):
        self.append(s)


def today_et(clock):
    return date.fromisoformat(clock["timestamp"][:10])   # Alpaca gives ET local time; date part is the ET date


def held_map(conn):
    return {r["ticker"]: r for r in q(conn, "SELECT t.*, d.source_url FROM trades t LEFT JOIN decisions d ON d.id=t.decision_id WHERE t.status='open'")}


# ------------------------------------------------------------------ snapshots
def snapshot(conn, alpaca, clock):
    acct = alpaca.account()
    pos = alpaca.positions()
    pv = sum(float(p["market_value"]) for p in pos)
    q(conn, "INSERT INTO portfolio_snapshots (equity, cash, positions_value) VALUES (%s,%s,%s)", (float(acct["equity"]), float(acct["cash"]), pv))
    open_trades = {t["ticker"]: t for t in q(conn, "SELECT * FROM trades WHERE status='open'")}
    for p in pos:
        t = open_trades.get(p["symbol"])
        days = 0
        if t and t["entry_at"]:
            ed = t["entry_at"].astimezone(timezone.utc).date()
            days = len([c for c in alpaca.calendar(ed, today_et(clock)) if date.fromisoformat(c["date"]) > ed])
        q(conn, "INSERT INTO positions_snapshot (ticker, qty, market_value, trading_day_count) VALUES (%s,%s,%s,%s)", (p["symbol"], float(p["qty"]), float(p["market_value"]), days))
    return float(acct["equity"]), float(acct["cash"])


# ------------------------------------------------------------------ orders
def record_decision(conn, run_id, ev_id, action, parts, total, conf, reason, url, model, gate_result):
    return one(conn, """INSERT INTO decisions (event_id, run_id, score_total, score_parts, action, confidence, reason, source_url, model, gate_result)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (event_id) DO NOTHING RETURNING id""",
               (ev_id, run_id, total, j(parts), action, conf, reason, url, model, gate_result))


def window_end(rules):
    from datetime import date as _d
    v = rules.get("window_end_date")
    return v if isinstance(v, _d) else _d.fromisoformat(str(v)) if v else None


def effective_due(due, rules):
    """Normal due date, but never later than the last pilot day: everything is flat by that day's close."""
    end = window_end(rules)
    return min(due, end) if (due and end) else due


def buys_closed_reason(rules, today, now_utc):
    """None while buying is allowed; a reason once the pilot window is over or the last day's cut-off has passed."""
    end = window_end(rules)
    if not end:
        return None
    if today > end:
        return f"the pilot window ended on {end}: no new buys"
    if today == end:
        hh, mm = (str(rules.get("last_buy_utc_on_window_end", "19:30")).split(":") + ["0"])[:2]
        if (now_utc.hour, now_utc.minute) >= (int(hh), int(mm)):
            return f"last pilot day ({end}): no new buys after {int(hh):02d}:{int(mm):02d} UTC so every trade can close by the US close"
    return None


def execute_buy(conn, alpaca, rules, clock, decision_id, ticker, qty, source_id, dry_run):
    assert_paper()
    if dry_run:
        return None
    o = alpaca.place_market(ticker, qty, "buy", f"anch-{decision_id}-buy")
    o = alpaca.wait_fill(o["id"])
    filled = float(o.get("filled_qty") or 0)
    if o.get("status") != "filled" and filled == 0:
        alpaca.cancel(o["id"])
        return {"unfilled": o.get("status")}
    due = effective_due(alpaca.trading_days_after(today_et(clock), rules["hold_days"]), rules)
    px = float(o["filled_avg_price"])
    return one(conn, """INSERT INTO trades (decision_id, ticker, alpaca_order_id, side, qty, entry_price, entry_at, exit_due_date, status, source_id)
                        VALUES (%s,%s,%s,'buy',%s,%s,now(),%s,'open',%s) RETURNING id, qty, entry_price""",
               (decision_id, ticker, o["id"], filled, px, due, source_id))


def execute_sell(conn, alpaca, trade, reason, clock, rules, equity_ctx, dry_run):
    """Sell one open trade. Safety gate runs first; exits are allowed even when paused or AI is killed."""
    ctx = dict(equity_ctx, rules=rules, held_for_sell=True, market_open=clock["is_open"])
    fails = gate_check({"side": "sell", "ticker": trade["ticker"]}, ctx)
    if fails:
        return False, "; ".join(fails)
    if dry_run:
        return True, f"dry-run: would sell ({reason})"
    assert_paper()
    o = alpaca.place_market(trade["ticker"], trade["qty"], "sell", f"anch-{trade['id']}-sell")
    o = alpaca.wait_fill(o["id"])
    if o.get("status") != "filled":
        return False, f"sell order not filled (status {o.get('status')}); will retry next run"
    px = float(o["filled_avg_price"])
    pnl_usd = (px - trade["entry_price"]) * trade["qty"]
    pnl_pct = (px - trade["entry_price"]) / trade["entry_price"] * 100
    q(conn, "UPDATE trades SET status='closed', exit_price=%s, exit_at=now(), exit_reason=%s, exit_order_id=%s, pnl_pct=%s, pnl_usd=%s WHERE id=%s",
      (px, reason, o["id"], round(pnl_pct, 4), round(pnl_usd, 2), trade["id"]))
    return True, f"sold {trade['ticker']} at {px:.2f} ({pnl_pct:+.2f}%): {reason}"


# ------------------------------------------------------------------ exits
def check_exits(conn, alpaca, rules, clock, notes, dry_run=False, closing=False):
    if not clock["is_open"]:
        notes.add("exits skipped: market closed")
        return 0
    acct = alpaca.account()
    pos = {p["symbol"]: p for p in alpaca.positions()}
    today = today_et(clock)
    base = {"base_url": alpaca.base, "equity": float(acct["equity"]), "cash": float(acct["cash"])}
    sold = 0
    for t in q(conn, "SELECT * FROM trades WHERE status='open' ORDER BY id"):
        p = pos.get(t["ticker"])
        if not p:
            q(conn, "UPDATE trades SET status='closed', exit_reason='reconciled: no Alpaca position found', exit_at=now(), pnl_pct=0, pnl_usd=0, exit_price=entry_price WHERE id=%s", (t["id"],))
            notes.add(f"WARNING {t['ticker']}: open trade {t['id']} had no Alpaca position; closed as reconciled")
            continue
        price = float(p["current_price"])
        eff = effective_due(t["exit_due_date"], rules)
        due = eff and (today >= eff if closing else today > eff)
        sell, why = rubric.exit_decision(t["entry_price"], price, 0, bool(due), rules)
        if not sell:
            continue
        ok, msg = execute_sell(conn, alpaca, t, why, clock, rules, base, dry_run)
        notes.add(("EXIT " if ok else "EXIT FAILED ") + f"{t['ticker']}: {msg}")
        sold += ok
    return sold


# ------------------------------------------------------------------ news -> decisions
def market_context(alpaca, ev, cache):
    t = ev["ticker"]
    if t in cache:
        return cache[t]
    price, snap = alpaca.last_price(t)
    bars = alpaca.daily_bars(t)
    avg_vol = sum(b["v"] for b in bars[-20:]) / max(len(bars[-20:]), 1) if bars else None
    ref = alpaca.price_at(t, ev["published_at"]) if ev.get("published_at") else None
    if ref is None:
        ref = (snap.get("prevDailyBar") or {}).get("c")
    move = ((price - ref) / ref * 100) if ref else None
    cache[t] = {"price": price, "avg_vol": avg_vol, "ref": ref, "move_pct": None if move is None else round(move, 2)}
    return cache[t]


def prefilter(conn, rules, now, notes):
    """Mark junk in code BEFORE any AI call. Returns candidate events ranked by trust x freshness."""
    lim = rules["freshness_limit_hours"]
    cands = []
    for e in q(conn, """SELECT e.*, s.name AS source, s.trust_score, s.tier AS source_tier FROM news_events e JOIN sources s ON s.id=e.source_id
                        WHERE e.status='new' ORDER BY e.id DESC LIMIT 400"""):
        why = None
        if not e["ticker"]:
            why = "market-wide news, no single stock to trade"
        elif e["published_at"] is None:
            why = "no timestamp"
        elif rubric.age_hours(e["published_at"], now) > lim:
            why = f"older than {lim:g} hours (freshness score 0)"
        elif e["ticker"] in rules["exclude_tickers"] or (rules["include_tickers"] and e["ticker"] not in rules["include_tickers"]):
            why = "outside the allowed universe rule"
        if why:
            q(conn, "UPDATE news_events SET status='filtered', filter_reason=%s WHERE id=%s", (why, e["id"]))
        else:
            e["age_hours"] = rubric.age_hours(e["published_at"], now)
            # Ordering only (never a buy/skip decision): spend the limited AI calls on items with substance first.
            e["tier"] = rubric.catalyst_tier(e["headline"], e["source"])
            e["prio"] = e["trust_score"] * rubric.freshness_score(e["age_hours"], lim) * rubric.catalyst_hint(e["headline"], e["source"])
            cands.append(e)
    cands.sort(key=lambda x: (x["tier"], -x["prio"]))      # earnings/FDA/M&A/contracts/material 8-Ks first, routine analyst notes last
    return cands


def judge_allowance(conn, rules, clock, now=None):
    """How many events this run may send to the AI: the AI budget still unspent, spread over the runs left before the close, capped by the per-run ceiling.
    Judging stops at (kill level - reserve), so the kill-switch can never switch buying off early in the session."""
    now = now or datetime.now(timezone.utc)
    ceiling = int(rules["max_judgements_per_run"])
    usable = int(rules["ai_daily_request_budget"] * rules["ai_kill_pct"] / 100 * (1 - rules.get("ai_reserve_pct", 10.0) / 100))
    left = usable - ai_status(conn, rules)["calls_today"]
    if left <= 0:
        return 0
    try:
        mins_left = max(0.0, (datetime.fromisoformat(str(clock["next_close"])) - now).total_seconds() / 60)
    except (KeyError, ValueError, TypeError):
        mins_left = 390.0                                           # unknown: assume a full session
    starts = [r["started_at"] for r in q(conn, "SELECT started_at FROM runs WHERE kind='trade' AND started_at >= date_trunc('day', now() AT TIME ZONE 'UTC') ORDER BY started_at")]
    gaps = sorted((b - a).total_seconds() / 60 for a, b in zip(starts, starts[1:]) if (b - a).total_seconds() < 5400)
    interval = min(60.0, max(5.0, gaps[len(gaps) // 2])) if len(gaps) >= 3 else float(rules.get("run_interval_minutes", 10))
    runs_left = max(1, math.ceil(mins_left / interval))
    return max(1, min(ceiling, math.ceil(left / runs_left)))


def process_news(conn, alpaca, ai, rules, clock, run_id, notes, dry_run=False, allowance=None):
    now = datetime.now(timezone.utc)
    allowance = rules["max_judgements_per_run"] if allowance is None else allowance
    cands = prefilter(conn, rules, now, notes)
    notes.add(f"{len(cands)} fresh single-stock events after code filter")
    held = held_map(conn)
    cache, judged, bought, reasons, lookups = {}, 0, 0, [], 0
    ai_state = ai_status(conn, rules)
    for ev in cands:
        if judged >= allowance:
            if allowance == 0:
                notes.add("AI budget for the session is used up (kept below the kill level): no new judgements")
            break
        if ai_state["killed"]:
            notes.add("AI cost kill-switch tripped: no new AI calls this run")
            reasons.append("AI daily budget exhausted")
            break
        if lookups >= 40:        # time/API cap per run; the rest wait for the next run (still fresh) or go stale
            notes.add("market-data lookup cap (40) reached; remaining events wait for the next run")
            break
        lookups += ev["ticker"] not in cache
        try:
            mc = market_context(alpaca, ev, cache)
        except AlpacaError as e:
            notes.add(f"market data failed for {ev['ticker']}: {str(e)[:90]}")
            q(conn, "UPDATE news_events SET status='filtered', filter_reason=%s WHERE id=%s", ("no market data for this ticker (not tradable on Alpaca)", ev["id"]))
            continue
        liq = rubric.liquidity_score(mc["price"], mc["avg_vol"], rules["min_price"], rules["min_avg_volume"])
        is_held = ev["ticker"] in held
        if liq == 0 and not is_held:
            q(conn, "UPDATE news_events SET status='filtered', filter_reason=%s WHERE id=%s", ("illiquid or penny stock", ev["id"]))
            continue
        if str(ev["source"]).startswith("SEC") and not ev.get("summary") and set(re.findall(r"Item (\d\.\d\d)", ev["headline"])) & rubric._SEC_CATALYST_ITEMS:
            text = news.fetch_filing_text(ev["url"])                  # the press release inside the 8-K, so the AI is not judging a bare item header
            if text:
                ev["summary"] = text
                q(conn, "UPDATE news_events SET summary=%s WHERE id=%s", (text, ev["id"]))
            else:
                notes.add(f"8-K text unavailable for {ev['ticker']}: judged on the header only")
        try:
            a = judge(ai, ev, {"held": is_held, "age_hours": ev["age_hours"], "move_pct": mc["move_pct"]})
        except AIUnavailable as e:
            notes.add(f"AI unavailable: {e}")
            reasons.append(f"AI unavailable ({str(e)[:80]})")
            break
        judged += 1
        ai_state["calls_today"] += 1
        q(conn, "UPDATE news_events SET status='judged' WHERE id=%s", (ev["id"],))
        directional_move = mc["move_pct"] if a["direction"] != "bearish" else (-mc["move_pct"] if mc["move_pct"] is not None else None)
        parts = {"catalyst": a["catalyst"], "surprise": a["surprise"], "freshness": rubric.freshness_score(ev["age_hours"], rules["freshness_limit_hours"]),
                 "not_priced_in": rubric.not_priced_in_score(directional_move), "source_trust": rubric.trust_score_10(ev["trust_score"]), "liquidity": liq}
        total = rubric.total_score(parts)
        detail = {"scores": parts, "why": {"catalyst": a["catalyst_why"], "surprise": a["surprise_why"]}, "price_move_pct": mc["move_pct"], "direction": a["direction"], "sector": a["sector"]}
        need = rubric.required_confidence(ev["trust_score"], rules["min_confidence"])
        model = ai.model
        # --- held stock: AI may recommend an early sell; code gate still applies
        if is_held:
            if a["action"] == "sell" and a["direction"] == "bearish":
                t = held[ev["ticker"]]
                did = record_decision(conn, run_id, ev["id"], "sell", detail, total, a["confidence"], a["reason"], ev["url"], model, "pending")
                ok, msg = execute_sell(conn, alpaca, t, f"AI early sell on bad news: {a['reason']}", clock, rules, _acct_ctx(alpaca), dry_run)
                if did:
                    q(conn, "UPDATE decisions SET gate_result=%s WHERE id=%s", ("passed" if ok else f"rejected: {msg}", did["id"]))
                notes.add(("EARLY SELL " if ok else "EARLY SELL FAILED ") + f"{ev['ticker']}: {msg}")
            else:
                record_decision(conn, run_id, ev["id"], "skip", detail, total, a["confidence"], "Held stock; no sell needed. " + a["reason"], ev["url"], model, "n/a")
            continue
        # --- buy decision
        skip, mode, tag = None, None, ""
        deal = rubric.is_deal_event(ev["headline"], ev.get("source_tier"))
        named = rubric.is_named_event(ev["headline"], ev["source"])
        if a["direction"] != "bullish" or a["action"] == "sell":
            skip = f"AI says {a['action']} ({a['direction']}): {a['reason']}"
        else:
            mode = rubric.entry_mode(total, rules, deal, named)
            if mode is None:
                skip = (f"AI says {a['action']} ({a['direction']}): {a['reason']}" if a["action"] != "buy"
                        else f"score {total} below the buy threshold {rules['buy_threshold']}: {a['reason']}")
            elif mode in ("normal", "deal") and a["action"] != "buy":
                skip = f"AI says {a['action']} ({a['direction']}): {a['reason']}"
            elif a["confidence"] < need:
                skip = f"AI confidence {a['confidence']:.2f} below the {need:.2f} needed for this source's trust: {a['reason']}"
        if mode == "deal":
            tag = f"[Deal exception (owner-approved): score {total} is under {rules['buy_threshold']} but at least {rules['deal_buy_threshold']} for a deal event] "
        elif mode == "reduced":
            tag = f"[Reduced-size entry (owner-approved): score {total} is in the {rules['reduced_buy_floor']} to {rules['buy_threshold']} band, bought at {rules['reduced_buy_pct']}% of the portfolio] "
        if skip:
            record_decision(conn, run_id, ev["id"], "skip", detail, total, a["confidence"], skip, ev["url"], model, "n/a")
            continue
        acct = alpaca.account()
        equity, cash = float(acct["equity"]), float(acct["cash"])
        existing = sum(float(p["market_value"]) for p in alpaca.positions() if p["symbol"] == ev["ticker"])
        qty, notional = size_buy(total, mc["price"], equity, cash, existing, rules, pct_override=rubric.mode_position_pct(total, rules, mode))
        order = {"side": "buy", "ticker": ev["ticker"], "notional": notional, "source_url": ev["url"], "reason": tag + a["reason"], "age_hours": ev["age_hours"], "sector": a["sector"]}
        dd = max(0.0, (rules["starting_equity"] - equity) / rules["starting_equity"] * 100)
        gctx = {"base_url": alpaca.base, "rules": rules, "equity": equity, "cash": cash, "existing_value": existing, "open_tickers": set(held),
                "market_open": clock["is_open"], "ai_killed": ai_state["killed"], "drawdown_pct": dd,
                "buys_closed": buys_closed_reason(rules, today_et(clock), datetime.now(timezone.utc))}
        fails = gate_check(order, gctx) if qty > 0 else ["position size rounds to zero shares"]
        did = record_decision(conn, run_id, ev["id"], "buy", detail, total, a["confidence"], tag + a["reason"], ev["url"], model, "passed" if not fails else "rejected: " + "; ".join(fails))
        if fails:
            notes.add(f"BUY REJECTED by gate {ev['ticker']}: {'; '.join(fails)}")
            reasons.append(f"gate rejected {ev['ticker']}")
            continue
        if not did:
            continue
        res = execute_buy(conn, alpaca, rules, clock, did["id"], ev["ticker"], qty, ev["source_id"], dry_run)
        if dry_run:
            notes.add(f"DRY-RUN would BUY {qty} {ev['ticker']} (score {total})")
        elif res and "unfilled" in res:
            notes.add(f"BUY not filled {ev['ticker']}: {res['unfilled']}")
        else:
            bought += 1
            held[ev["ticker"]] = res
            notes.add(f"BUY {qty} {ev['ticker']} @ {res['entry_price']:.2f} (score {total}, {rubric.mode_position_pct(total, rules, mode)}% target, {mode} entry)")
    notes.add(f"judged {judged}, bought {bought}")
    return bought


def pct(total, rules):
    return rubric.position_pct(total, rules)


def _acct_ctx(alpaca):
    a = alpaca.account()
    return {"base_url": alpaca.base, "equity": float(a["equity"]), "cash": float(a["cash"])}

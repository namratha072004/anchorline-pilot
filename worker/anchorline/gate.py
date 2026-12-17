"""Safety gate: the 'human review' substitute. Pure function: returns a list of failures (empty = pass).
Runs before EVERY order. Never raises for a normal rejection; the caller logs the reason."""
from __future__ import annotations
from .config import PAPER_URL
from .links import is_article_url


def gate_check(order, ctx):
    """
    order: side, ticker, notional (buy: cost incl. slippage buffer), source_url, reason, age_hours, sector
    ctx:   base_url, rules, equity, cash, existing_value (ticker position value),
           open_tickers (set), market_open, ai_killed, held_for_sell (bool), drawdown_pct
    """
    fails = []
    r = ctx["rules"]
    if str(ctx.get("base_url", "")).rstrip("/") != PAPER_URL:
        fails.append("trading base URL is not the Alpaca paper endpoint")
    if not ctx.get("market_open"):
        fails.append("market is closed for this order type")
    side = order["side"]
    if side == "sell":
        if not ctx.get("held_for_sell"):
            fails.append("no open position to sell (no shorting)")
        return fails          # exits are allowed even when paused/killed; the checks above still apply
    # ---- buys
    if not order.get("source_url"):
        fails.append("decision has no source URL")
    else:
        ok_link, why_link = is_article_url(order["source_url"])
        if not ok_link:
            fails.append(f"source link is not an article-level URL: {why_link}")
    if not (order.get("reason") or "").strip():
        fails.append("decision has no written reason")
    lim = r.get("freshness_limit_hours", 24)
    if order.get("age_hours") is None or order["age_hours"] > lim:
        fails.append(f"news is older than the {lim}h freshness limit (or has no timestamp)")
    if r.get("trading_paused"):
        fails.append("trading is paused by a rule (freeze)")
    if ctx.get("buys_closed"):
        fails.append(ctx["buys_closed"])
    if ctx.get("ai_killed"):
        fails.append("daily AI cost kill-switch has tripped: no new buys")
    if ctx.get("drawdown_pct", 0) >= r["drawdown_halt_pct"]:
        fails.append(f"drawdown {ctx['drawdown_pct']:.1f}% reached the {r['drawdown_halt_pct']}% halt: no new buys")
    t = order["ticker"]
    if t in ctx.get("open_tickers", set()) or ctx.get("existing_value", 0) > 0:
        fails.append("ticker already has an open position")
    if r.get("exclude_tickers") and t in r["exclude_tickers"]:
        fails.append("ticker is excluded by a rule")
    if r.get("include_tickers") and t not in r["include_tickers"]:
        fails.append("ticker is not in the allowed universe rule")
    sec = (order.get("sector") or "").lower()
    if r.get("exclude_sectors") and sec and sec in r["exclude_sectors"]:
        fails.append(f"sector '{sec}' is excluded by a rule")
    if r.get("include_sectors") and sec not in r["include_sectors"]:
        fails.append("sector is not in the allowed sectors rule")
    equity, cash = ctx["equity"], ctx["cash"]
    cap = r["position_max_pct"] / 100 * equity
    if ctx.get("existing_value", 0) + order["notional"] > cap + 1e-6:
        fails.append(f"position would exceed the {r['position_max_pct']}% per-stock cap")
    reserve = r["cash_reserve_pct"] / 100 * equity
    if order["notional"] > cash - reserve + 1e-6:
        fails.append("order cost exceeds available cash (no margin, cash must stay above the reserve)")
    if len(ctx.get("open_tickers", ())) >= r["max_open_positions"]:
        fails.append("maximum open positions reached")
    return fails


def size_buy(score, price, equity, cash, existing_value, rules, slippage=0.005, pct_override=None):
    """Dollar size and whole-share qty, cut down to the cap and to cash. Returns (qty, notional_with_buffer)."""
    from .rubric import position_pct
    pct = position_pct(score, rules) if pct_override is None else pct_override
    target = equity * pct / 100
    cap_room = rules["position_max_pct"] / 100 * equity - existing_value
    cash_room = cash - rules["cash_reserve_pct"] / 100 * equity
    notional = max(0.0, min(target, cap_room, cash_room))
    unit = price * (1 + slippage)
    qty = int(notional // unit)
    return qty, round(qty * unit, 2)

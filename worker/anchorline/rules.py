"""Pilot rules: defaults, versioned overrides in the `rules` table, and bounds for email changes.
All numbers are ASSUMED mentor-style defaults (see docs/PROJECT_CONTEXT.md, Open items)."""
from __future__ import annotations
from .db import q, one, j

DEFAULTS = {
    "starting_equity": 100000.0,
    "buy_threshold": 7.0,           # score out of 10
    "position_min_pct": 5.0,        # size at score == threshold
    "position_max_pct": 10.0,       # the cap per stock, % of portfolio value
    "hold_days": 3,                 # sell by end of Nth trading day after entry
    "stop_loss_pct": 3.0,
    "take_profit_pct": 4.0,
    "trading_paused": False,
    "freshness_limit_hours": 24.0,
    "min_confidence": 0.55,         # base; raised for less-trusted sources
    "cash_reserve_pct": 1.0,        # never spend the last 1% of equity
    "max_open_positions": 12,
    "min_price": 5.0,
    "min_avg_volume": 500000,       # consolidated daily shares (SIP bars, delayed)
    "max_judgements_per_run": 12,   # CEILING per run; the real number is paced by the AI budget left (trader.judge_allowance)
    "ai_reserve_pct": 10.0,         # judging stops at (kill level - 10%), leaving room for email/retry calls, so the kill-switch never trips mid-session
    "run_interval_minutes": 10,     # assumed cadence of the owner's cron-job.org trade timer; the code prefers the cadence it actually observes
    "ai_daily_request_budget": 250, # ASSUMED Gemini free-tier requests/day; see docs/COST.md
    "ai_alert_pct": 70.0,
    "ai_kill_pct": 100.0,
    "drawdown_halt_pct": 5.0,       # ASSUMED: new buys stop if equity is 5% under start
    "include_tickers": [],
    "exclude_tickers": [],
    "include_sectors": [],
    "exclude_sectors": [],
    "report_detail": "short",       # short | detailed
    "window_end_date": "2026-12-18",  # last pilot day (US/Eastern): every position is sold by that day's close; no email may change this
    "last_buy_utc_on_window_end": "19:30",
    # Owner-approved exceptions, 17 Dec 2026 (not changeable by email). Everything else about buying is unchanged.
    "deal_buy_threshold": 6.5,      # (1) deal events only: cash offer with a stated per-share price, or a definitive merger/buyout agreement
    "reduced_buy_floor": 6.0,       # (2) any event scoring floor..buy_threshold with a named event, bullish AI view and enough confidence
    "reduced_buy_pct": 2.0,         #     ...is bought at this % of the portfolio instead of the normal 5% to 10%  # no new buys after this time on the last day, so each trade can finish before the close
}

# What an email from Karthik may change, and the allowed range. Anything else is refused.
# (type, min, max) or ("enum", [...]) or ("bool",) or ("list",)
BOUNDS = {
    "position_max_pct": ("num", 1, 25),
    "position_min_pct": ("num", 1, 25),
    "hold_days": ("int", 1, 10),
    "buy_threshold": ("num", 5, 10),
    "stop_loss_pct": ("num", 0.5, 20),
    "take_profit_pct": ("num", 0.5, 50),
    "trading_paused": ("bool",),
    "include_tickers": ("list",),
    "exclude_tickers": ("list",),
    "include_sectors": ("list",),
    "exclude_sectors": ("list",),
    "report_detail": ("enum", ["short", "detailed"]),
}


def validate_change(key, value):
    """Return (ok, cleaned_value_or_reason)."""
    if key not in BOUNDS:
        return False, f"'{key}' is not a rule an email may change"
    spec = BOUNDS[key]
    kind = spec[0]
    try:
        if kind in ("num", "int"):
            if isinstance(value, bool):
                return False, "must be a number"
            v = float(value)
            if kind == "int":
                if v != int(v):
                    return False, "must be a whole number"
                v = int(v)
            if not (spec[1] <= v <= spec[2]):
                return False, f"{v} is outside the allowed range {spec[1]} to {spec[2]}"
            return True, v
        if kind == "bool":
            if isinstance(value, bool):
                return True, value
            return False, "must be true or false"
        if kind == "enum":
            return (True, value) if value in spec[1] else (False, f"must be one of {spec[1]}")
        if kind == "list":
            if not isinstance(value, list) or not all(isinstance(x, str) and 0 < len(x) <= 40 for x in value) or len(value) > 50:
                return False, "must be a short list of text items"
            return True, [x.strip().upper() if "tickers" in key else x.strip().lower() for x in value]
    except (TypeError, ValueError):
        return False, "invalid value"
    return False, "invalid"


def get_rules(conn):
    """Defaults overlaid with the latest row per key."""
    out = dict(DEFAULTS)
    for r in q(conn, "SELECT DISTINCT ON (key) key, value FROM rules ORDER BY key, id DESC"):
        out[r["key"]] = r["value"]
    # Cross-rule sanity: min size can never exceed the cap.
    if out["position_min_pct"] > out["position_max_pct"]:
        out["position_min_pct"] = out["position_max_pct"]
    return out


def set_rule(conn, key, value, changed_by, source_email_id=None):
    q(conn, "INSERT INTO rules (key, value, changed_by, source_email_id) VALUES (%s,%s,%s,%s)",
      (key, j(value), changed_by, source_email_id))


def seed_defaults(conn):
    """Store defaults once so the rule history is complete and visible in the database."""
    have = {r["key"] for r in q(conn, "SELECT DISTINCT key FROM rules")}
    for k, v in DEFAULTS.items():
        if k not in have:
            set_rule(conn, k, v, "system-default")

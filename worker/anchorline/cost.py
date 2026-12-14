"""AI cost + burn: spend today / this month, burn meter, alert and kill-switch levels."""
from __future__ import annotations
from .db import one


def ai_status(conn, rules):
    d = one(conn, """SELECT count(*) FILTER (WHERE ok) AS ok_calls, count(*) AS calls,
                     coalesce(sum(input_tokens),0) AS tin, coalesce(sum(output_tokens),0) AS tout, coalesce(sum(est_cost_usd),0) AS cost
                     FROM ai_calls WHERE created_at >= date_trunc('day', now() AT TIME ZONE 'UTC')""")
    m = one(conn, "SELECT coalesce(sum(est_cost_usd),0) AS cost, count(*) AS calls FROM ai_calls WHERE created_at >= date_trunc('month', now() AT TIME ZONE 'UTC')")
    budget = rules["ai_daily_request_budget"]
    burn = d["calls"] / budget * 100 if budget else 0
    return {"calls_today": d["calls"], "tokens_in": d["tin"], "tokens_out": d["tout"], "est_cost_today": float(d["cost"]),
            "est_cost_month": float(m["cost"]), "calls_month": m["calls"], "burn_pct": round(burn, 1),
            "alert": burn >= rules["ai_alert_pct"], "killed": burn >= rules["ai_kill_pct"]}

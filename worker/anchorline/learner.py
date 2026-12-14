"""After a trade closes, move its source's trust by a small smoothed step and record why."""
from __future__ import annotations
from .db import q
from .rubric import outcome_signal, new_trust


def learn(conn):
    rows = q(conn, "SELECT id, pnl_pct, source_id FROM trades WHERE status='closed' AND learned=false AND source_id IS NOT NULL ORDER BY id")
    out = []
    for t in rows:
        s = q(conn, "SELECT trust_score FROM sources WHERE id=%s", (t["source_id"],))[0]
        sig = outcome_signal(t["pnl_pct"] or 0)
        new = new_trust(s["trust_score"], sig)
        q(conn, "UPDATE sources SET trust_score=%s, trades_count=trades_count+1, updated_at=now() WHERE id=%s", (new, t["source_id"]))
        q(conn, "INSERT INTO source_trust_log (source_id, trade_id, signal, old_trust, new_trust) VALUES (%s,%s,%s,%s,%s)", (t["source_id"], t["id"], sig, s["trust_score"], new))
        q(conn, "UPDATE trades SET learned=true WHERE id=%s", (t["id"],))
        out.append((t["id"], sig, s["trust_score"], new))
    return out

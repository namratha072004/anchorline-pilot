"""Job entry point: python -m anchorline.run <collect|trade|close|learn|report|dryrun> [--force]
Every job writes a `runs` row so a silent failure is impossible: errors are stored and shown in the report."""
from __future__ import annotations
import sys
import traceback
from datetime import datetime, timezone
from .config import assert_paper, PaperOnlyError
from .db import connect, q, one
from .rules import get_rules, seed_defaults
from .alpaca import Alpaca, AlpacaError
from .gemini import Gemini
from . import trader, news, learner


def start_run(conn, kind):
    return one(conn, "INSERT INTO runs (kind) VALUES (%s) RETURNING id", (kind,))["id"]


def finish_run(conn, rid, ok, error, notes):
    q(conn, "UPDATE runs SET finished_at=now(), ok=%s, error=%s, notes=%s WHERE id=%s", (ok, (error or "")[:1500] or None, "\n".join(notes)[:4000], rid))


GUARDED = {"trade": 4, "close": 4, "learn": 4}        # kind -> minutes. Slots may be as close as 10 minutes, so only a second trigger inside 4 minutes (a double-fire of one slot) is a duplicate.


def recent_duplicate(conn, kind, rid, minutes=None):
    """A finished OK run of the same kind that started within the slot window means this trigger is a duplicate
    (cron-job.org and GitHub's backup schedule can both fire the same slot). Failed runs do not block a retry."""
    minutes = minutes or GUARDED.get(kind)
    if not minutes:
        return None
    return one(conn, "SELECT id, started_at FROM runs WHERE kind=%s AND ok=true AND finished_at IS NOT NULL AND id<>%s "
                     "AND started_at > now() - make_interval(mins => %s) ORDER BY id DESC LIMIT 1", (kind, rid, minutes))


def alert_halt(conn, msg):
    """Loud failure path for a paper-only breach: log, then email (best effort)."""
    try:
        from .emailer import send_alert
        send_alert(conn, "ANCHORLINE HALT: " + msg)
    except Exception:
        pass


def do_inbox(conn, rules, ai, notes):
    try:
        from .inbox import process_inbox
        notes.add(process_inbox(conn, ai))
    except Exception as e:
        notes.add(f"INBOX ERROR: {type(e).__name__}: {str(e)[:150]}")


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    kind = argv[0] if argv else "dryrun"
    force = "--force" in argv
    dry = kind == "dryrun"
    conn = connect(autocommit=True)
    work = connect(autocommit=False) if dry else conn     # dry run writes to a transaction we roll back
    notes = trader.Notes()
    rid = start_run(conn, kind)
    ok, err = True, None
    try:
        assert_paper()                                   # startup check (hard rule 1)
        seed_defaults(conn)
        news.seed_sources(conn)
        alpaca = Alpaca()
        clock = alpaca.clock()
        rules = get_rules(work)
        ai = Gemini(conn, run_id=rid)                    # ai_calls always go to the real connection
        dup = None if force else recent_duplicate(conn, kind, rid)
        if dup:
            notes.add(f"skipped: duplicate trigger (same job already ran OK at {dup['started_at']:%H:%M} UTC, run {dup['id']})")
        elif kind == "collect":
            do_inbox(work, rules, ai, notes)
            rules = get_rules(work)
            items, errs = news.collect(alpaca)
            notes.add(f"collected {len(items)} items; stored {len(news.store(work, items))} new")
            for e in errs:
                notes.add("SOURCE ERROR " + e)
            trader.snapshot(work, alpaca, clock)
        elif kind in ("trade", "dryrun"):
            if not clock["is_open"] and not force:
                notes.add(f"market closed (next open {clock['next_open']}); nothing to do")
            else:
                do_inbox(work, rules, ai, notes)
                rules = get_rules(work)
                trader.check_exits(work, alpaca, rules, clock, notes, dry_run=dry)
                items, errs = news.collect(alpaca)
                for e in errs:
                    notes.add("SOURCE ERROR " + e)
                notes.add(f"collected {len(items)} items; stored {len(news.store(work, items))} new")
                allowance = trader.judge_allowance(work, rules, clock)
                notes.add(f"AI pacing: up to {allowance} events judged this run")
                trader.process_news(work, alpaca, ai, rules, clock, rid, notes, dry_run=dry, allowance=allowance)
                trader.snapshot(work, alpaca, clock)
        elif kind == "close":
            if not clock["is_open"]:
                notes.add("market closed; no closing check needed")
            else:
                trader.check_exits(work, alpaca, rules, clock, notes, closing=True)
                trader.snapshot(work, alpaca, clock)
        elif kind == "learn":
            for tid, sig, old, new in learner.learn(work):
                notes.add(f"trust update from trade {tid}: signal {sig:+d}, {old:.3f} -> {new:.3f}")
            trader.snapshot(work, alpaca, clock)
        elif kind == "inbox":
            do_inbox(work, rules, ai, notes)             # email only: idempotent by message_id, no market calls, no duplicate guard
        elif kind == "report":
            from .report import send_daily_report
            notes.add(send_daily_report(work, alpaca, ai, force=force))
        else:
            raise ValueError(f"unknown job {kind}")
        if dry:
            work.rollback()
    except PaperOnlyError as e:
        ok, err = False, f"PAPER-ONLY BREACH: {e}"
        alert_halt(conn, err)
    except Exception as e:
        ok, err = False, f"{type(e).__name__}: {e}"
        notes.add(traceback.format_exc()[-800:])
        try:
            if dry:
                work.rollback()
        except Exception:
            pass
    finish_run(conn, rid, ok, err, notes)
    print(f"[{kind}] ok={ok}" + (f" ERROR={err}" if err else ""))
    for n in notes:
        print(" -", n)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

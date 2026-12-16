"""Shared fixtures. DB tests run inside ONE transaction on a throw-away schema that is rolled back: nothing persists, and
production tables are never touched. Broker and AI are fakes; the code under test is the real pipeline."""
import sys
from datetime import datetime, timezone, timedelta, date
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "worker"))
from anchorline.config import PAPER_URL, assert_paper          # noqa: E402
from anchorline import db, rules as rules_mod, news            # noqa: E402

CLOCK_OPEN = {"is_open": True, "timestamp": "2026-12-15T10:00:00-05:00", "next_open": "x", "next_close": "y"}
CLOCK_SHUT = {"is_open": False, "timestamp": "2026-12-25T10:00:00-05:00", "next_open": "2026-12-28T09:30:00-05:00", "next_close": "y"}


class FakeAlpaca:
    base = PAPER_URL

    def __init__(self, equity=100000.0, cash=100000.0, prices=None, avg_vol=5_000_000, fail_tickers=()):
        self.equity, self.cash = equity, cash
        self.prices = prices or {}
        self.avg_vol = avg_vol
        self.fail = set(fail_tickers)
        self.orders, self.pos = [], {}
        self.ai_move = 0.0

    def price(self, s):
        return self.prices.get(s, 100.0)

    def account(self):
        mv = sum(p["qty"] * self.price(s) for s, p in self.pos.items())
        return {"equity": str(self.cash + mv if self.pos else self.equity), "cash": str(self.cash)}

    def positions(self):
        return [{"symbol": s, "qty": str(p["qty"]), "market_value": str(p["qty"] * self.price(s)), "current_price": str(self.price(s))} for s, p in self.pos.items()]

    def last_price(self, s):
        from anchorline.alpaca import AlpacaError
        if s in self.fail:
            raise AlpacaError("simulated Alpaca outage")
        return self.price(s), {"prevDailyBar": {"c": self.price(s)}}

    def daily_bars(self, s, days=25):
        return [{"v": self.avg_vol if not isinstance(self.avg_vol, dict) else self.avg_vol.get(s, 5_000_000)}] * 20

    def price_at(self, s, when):
        return self.price(s) / (1 + self.ai_move / 100)

    def calendar(self, a, b):
        d, out = a, []
        while d <= b:
            if d.weekday() < 5:
                out.append({"date": d.isoformat()})
            d += timedelta(days=1)
        return out

    def trading_days_after(self, d, n):
        return d + timedelta(days=n)

    def place_market(self, sym, qty, side, cid):
        assert_paper(self.base)
        px = self.price(sym)
        self.orders.append((sym, int(qty), side, cid))
        if side == "buy":
            self.cash -= qty * px
            self.pos[sym] = {"qty": qty}
        else:
            self.cash += qty * px
            self.pos.pop(sym, None)
        o = {"id": f"o{len(self.orders)}", "status": "filled", "filled_qty": str(qty), "filled_avg_price": str(px)}
        self.by_id = getattr(self, "by_id", {})
        self.by_id[o["id"]] = o
        return o

    def wait_fill(self, oid, seconds=0):
        return self.by_id[oid]

    def cancel(self, oid):
        pass


class FakeAI:
    model = "fake-flash"

    def __init__(self, fn):
        self.fn, self.calls, self.prompts = fn, 0, []

    def generate_json(self, purpose, system, user, schema):
        self.calls += 1
        self.prompts.append((system, user))
        return self.fn(user)


GOOD = {"direction": "bullish", "catalyst": 9, "catalyst_why": "raised guidance", "surprise": 8, "surprise_why": "beat consensus",
        "sector": "technology", "action": "buy", "confidence": 0.9, "reason": "Company raised full-year guidance after a beat."}


@pytest.fixture
def conn():
    import os
    if not os.environ.get("DATABASE_URL") and not (Path(__file__).resolve().parents[1] / ".env").exists():
        pytest.fail("DATABASE_URL is required for DB-backed evals (they run in a rolled-back transaction)")
    c = db.connect(autocommit=False)
    import uuid
    name = "eval_" + uuid.uuid4().hex[:10]          # unique: a crashed earlier run can never block this one
    c.execute(f"CREATE SCHEMA {name}")
    c.execute(f"SET LOCAL search_path TO {name}")
    for mig in sorted((Path(__file__).resolve().parents[1] / "worker" / "migrations").glob("*.sql")):
        c.execute(mig.read_text())
    news.seed_sources(c)
    yield c
    c.rollback()
    c.close()


@pytest.fixture
def rules(conn):
    return rules_mod.get_rules(conn)


def add_event(conn, ticker, headline, source="PR Newswire", age_min=30, url=None):
    item = dict(source=source, ticker=ticker, headline=headline, url=url or f"https://example.com/{ticker}/{abs(hash(headline))}",
                published_at=datetime.now(timezone.utc) - timedelta(minutes=age_min), summary="")
    return news.store(conn, [item])


def new_run(conn):
    return db.one(conn, "INSERT INTO runs (kind) VALUES ('test') RETURNING id")["id"]

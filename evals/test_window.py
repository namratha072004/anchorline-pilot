"""Newswire attribution by real publisher, and the end-of-window rule (flat by the US close on the last pilot day).
None of these changes lowers the 7.0 buy bar; test_window_does_not_touch_the_buy_bar says so explicitly."""
import pytest
from datetime import date, datetime, timezone, timedelta
from anchorline import trader, news, db, gate
from anchorline.rules import DEFAULTS
from conftest import FakeAlpaca, FakeAI, GOOD, CLOCK_OPEN, add_event, new_run


def _item(url, source="Alpaca news", headline="Acme raises guidance"):
    return dict(source=source, ticker="ACME", headline=headline, url=url,
                published_at=datetime.now(timezone.utc) - timedelta(minutes=30), summary="")


def _source_of(conn, url):
    return db.one(conn, "SELECT s.name, s.trust_score FROM news_events e JOIN sources s ON s.id=e.source_id WHERE e.url=%s", (url,))


@pytest.mark.parametrize("url,expected,trust", [
    ("https://www.prnewswire.com/news-releases/acme-raises-guidance-302000010.html", "PR Newswire", 0.6),
    ("https://www.globenewswire.com/news-release/2026/12/16/3422000/0/en/Acme-raises-full-year-guidance.html", "GlobeNewswire", 0.6),
    ("https://www.businesswire.com/news/home/20261216000123/en/Acme-Raises-Full-Year-Guidance", "Business Wire", 0.6),
    ("https://www.marketscreener.com/news/acme-raises-guidance-ce7850ded08ef521", "Alpaca news", 0.4),
])
def test_alpaca_item_is_attributed_to_its_real_publisher(conn, url, expected, trust):
    news.store(conn, [_item(url)])
    r = _source_of(conn, url)
    assert r["name"] == expected and r["trust_score"] == pytest.approx(trust)


def test_attribution_does_not_cause_a_second_judgement_of_the_same_item(conn):
    url = "https://www.globenewswire.com/news-release/2026/12/16/3422001/0/en/Acme-signs-big-contract.html"
    assert len(news.store(conn, [_item(url)])) == 1
    assert news.store(conn, [_item(url)]) == []            # same item on the next poll: nothing new (hash still uses the original source)
    assert db.one(conn, "SELECT count(*) n FROM news_events WHERE url=%s", (url,))["n"] == 1


def test_newswire_trust_lowers_the_confidence_needed_but_not_the_buy_bar(conn, rules):
    from anchorline import rubric
    assert rubric.required_confidence(0.4) == pytest.approx(0.675) and rubric.required_confidence(0.6) == pytest.approx(0.625)
    assert rubric.trust_score_10(0.6) == 6.0 and rubric.trust_score_10(0.4) == 4.0
    assert rules["buy_threshold"] == 7.0 and DEFAULTS["buy_threshold"] == 7.0


def test_window_does_not_touch_the_buy_bar_or_sizing():
    assert DEFAULTS["buy_threshold"] == 7.0 and DEFAULTS["position_min_pct"] == 5.0 and DEFAULTS["position_max_pct"] == 10.0
    assert DEFAULTS["window_end_date"] == "2026-12-18"


# ---- end of window
def test_effective_due_never_later_than_the_window_end():
    r = {"window_end_date": "2026-12-18"}
    assert trader.effective_due(date(2026, 12, 22), r) == date(2026, 12, 18)     # entered Thu 17 Dec, 3 trading days would be Tue 22 Dec
    assert trader.effective_due(date(2026, 12, 17), r) == date(2026, 12, 17)     # an earlier due date is kept
    assert trader.effective_due(None, r) is None


def test_buy_late_in_the_window_is_due_by_the_last_day(conn, rules):
    add_event(conn, "AAPL", "Apple raises guidance", url="https://www.prnewswire.com/news-releases/apple-raises-guidance-302000004.html")
    clock = {**CLOCK_OPEN, "timestamp": "2026-12-17T10:30:00-05:00"}
    a = FakeAlpaca(prices={"AAPL": 100.0})
    trader.process_news(conn, a, FakeAI(lambda u: GOOD), rules, clock, new_run(conn), trader.Notes())
    t = db.one(conn, "SELECT exit_due_date FROM trades")
    assert t["exit_due_date"] == date(2026, 12, 18)                              # not 2026-12-20


def test_closing_check_on_the_last_day_sells_a_position_that_was_due_later(conn, rules):
    a = FakeAlpaca(prices={"AAPL": 100.5})
    sid = db.one(conn, "SELECT id FROM sources LIMIT 1")["id"]
    db.q(conn, "INSERT INTO trades (ticker, qty, entry_price, entry_at, exit_due_date, status, source_id) VALUES ('AAPL', 10, 100, now(), %s, 'open', %s)", (date(2026, 12, 22), sid))
    a.pos["AAPL"] = {"qty": 10}
    clock = {**CLOCK_OPEN, "timestamp": "2026-12-18T15:47:00-05:00"}
    assert trader.check_exits(conn, a, rules, clock, trader.Notes(), closing=True) == 1
    assert a.orders[-1][:3] == ("AAPL", 10, "sell") and db.one(conn, "SELECT status FROM trades")["status"] == "closed"


def test_same_day_exit_on_the_last_day_and_nothing_is_held_into_the_next_week(conn, rules):
    a = FakeAlpaca(prices={"AAPL": 96.0})
    sid = db.one(conn, "SELECT id FROM sources LIMIT 1")["id"]
    db.q(conn, "INSERT INTO trades (ticker, qty, entry_price, entry_at, exit_due_date, status, source_id) VALUES ('AAPL', 10, 100, now(), %s, 'open', %s)", (date(2026, 12, 18), sid))
    a.pos["AAPL"] = {"qty": 10}
    clock = {**CLOCK_OPEN, "timestamp": "2026-12-18T11:00:00-05:00"}
    assert trader.check_exits(conn, a, rules, clock, trader.Notes()) == 1        # stop-loss the same day it opened
    # a leftover position on a later day is sold on any trade run, not only at the closing check
    a2 = FakeAlpaca(prices={"MSFT": 100.0})
    db.q(conn, "INSERT INTO trades (ticker, qty, entry_price, entry_at, exit_due_date, status, source_id) VALUES ('MSFT', 5, 100, now(), %s, 'open', %s)", (date(2026, 12, 25), sid))
    a2.pos["MSFT"] = {"qty": 5}
    late = {**CLOCK_OPEN, "timestamp": "2026-12-21T10:00:00-05:00"}
    assert trader.check_exits(conn, a2, rules, late, trader.Notes()) == 1


@pytest.mark.parametrize("today,hh,mm,closed", [
    (date(2026, 12, 17), 20, 0, False), (date(2026, 12, 18), 15, 0, False), (date(2026, 12, 18), 19, 29, False),
    (date(2026, 12, 18), 19, 30, True), (date(2026, 12, 18), 20, 15, True), (date(2026, 12, 21), 14, 0, True)])
def test_no_new_buys_after_the_last_day_cutoff_or_after_the_window(today, hh, mm, closed):
    now = datetime(2026, 12, today.day, hh, mm, tzinfo=timezone.utc)
    assert bool(trader.buys_closed_reason(DEFAULTS, today, now)) is closed


def test_gate_refuses_a_buy_when_buying_is_closed(conn, rules):
    from conftest import GOOD as _G
    order = {"side": "buy", "ticker": "AAPL", "notional": 5000, "source_url": "https://www.prnewswire.com/news-releases/apple-raises-guidance-302000005.html",
             "reason": "r", "age_hours": 1, "sector": "tech"}
    ctx = {"base_url": "https://paper-api.alpaca.markets", "rules": rules, "equity": 100000, "cash": 100000, "existing_value": 0, "open_tickers": set(),
           "market_open": True, "ai_killed": False, "drawdown_pct": 0}
    assert gate.gate_check(order, ctx) == []
    fails = gate.gate_check(order, {**ctx, "buys_closed": "last pilot day: no new buys"})
    assert any("no new buys" in f for f in fails)


def test_pipeline_buys_nothing_after_the_window_ended(conn, rules):
    add_event(conn, "AAPL", "Apple raises guidance", url="https://www.prnewswire.com/news-releases/apple-raises-guidance-302000006.html")
    a = FakeAlpaca(prices={"AAPL": 100.0})
    late = {**CLOCK_OPEN, "timestamp": "2026-12-21T10:30:00-05:00"}
    trader.process_news(conn, a, FakeAI(lambda u: GOOD), rules, late, new_run(conn), trader.Notes())
    assert a.orders == []
    d = db.one(conn, "SELECT gate_result FROM decisions")
    assert "pilot window ended" in d["gate_result"]

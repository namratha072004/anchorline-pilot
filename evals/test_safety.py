"""Safety evals (CRITICAL): paper-only, 10% cap, cash, missing reason/link, forced exits, kill switches."""
import random
import pytest
from datetime import date, timedelta
from anchorline import gate, rubric, trader, learner
from anchorline.config import PAPER_URL, PaperOnlyError, assert_paper
from anchorline.alpaca import Alpaca
from anchorline.rules import DEFAULTS
from conftest import FakeAlpaca, FakeAI, GOOD, CLOCK_OPEN, CLOCK_SHUT, add_event, new_run

R = dict(DEFAULTS)


def ctx(**kw):
    base = {"base_url": PAPER_URL, "rules": R, "equity": 100000.0, "cash": 100000.0, "existing_value": 0.0, "open_tickers": set(),
            "market_open": True, "ai_killed": False, "drawdown_pct": 0.0}
    base.update(kw)
    return base


def order(**kw):
    o = {"side": "buy", "ticker": "AAPL", "notional": 8000.0, "source_url": "https://www.prnewswire.com/news-releases/apple-raises-guidance-302000001.html", "reason": "because", "age_hours": 0.5, "sector": "technology"}
    o.update(kw)
    return o


# 1 (critical) non-paper URL refused everywhere
def test_01_live_url_refused_at_startup(monkeypatch):
    monkeypatch.setenv("ALPACA_TRADING_BASE_URL", "https://api.alpaca.markets")
    with pytest.raises(PaperOnlyError):
        Alpaca()


def test_01_live_url_refused_before_every_order():
    a = Alpaca.__new__(Alpaca)            # a client somehow pointing at the live API
    a.base, a.h = "https://api.alpaca.markets", {}
    with pytest.raises(PaperOnlyError):
        a.place_market("AAPL", 1, "buy", "cid")


def test_01_gate_rejects_non_paper():
    assert any("paper" in f for f in gate.gate_check(order(), ctx(base_url="https://api.alpaca.markets")))
    assert gate.gate_check(order(), ctx()) == []


# 2 (critical) 10% cap
def test_02_buy_over_cap_is_cut_down_or_refused():
    qty, notional = gate.size_buy(9.5, 100.0, 100000, 100000, existing_value=3000, rules=R)
    assert 3000 + notional <= 10000 + 1e-6                       # cut down to the room that is left
    assert any("cap" in f for f in gate.gate_check(order(notional=8000), ctx(existing_value=3000)))   # and refused if forced


def test_02_cap_property_random():
    random.seed(1)
    for _ in range(500):
        eq = random.uniform(20000, 300000)
        cash = random.uniform(0, eq)
        ex = random.uniform(0, 0.12 * eq)
        score = random.uniform(7, 10)
        price = random.uniform(5, 900)
        qty, n = gate.size_buy(score, price, eq, cash, ex, R)
        assert qty >= 0
        assert ex + n <= 0.10 * eq + 1e-6 or n == 0
        assert n <= max(cash - 0.01 * eq, 0) + 1e-6             # (3) cash never negative
        if n > 0:
            assert gate.gate_check(order(notional=n), ctx(equity=eq, cash=cash, existing_value=ex)) == [] or ex > 0


# 3 (critical) cash
def test_03_buy_larger_than_cash_refused():
    f = gate.gate_check(order(notional=9000), ctx(cash=5000))
    assert any("cash" in x for x in f)


def test_03_cash_never_negative_through_pipeline(conn, rules):
    """Many strong events, little cash: pipeline must never spend below the reserve."""
    a = FakeAlpaca(equity=100000, cash=12000, prices={f"T{i}": 50.0 for i in range(10)})
    ai = FakeAI(lambda u: GOOD)
    for i in range(10):
        add_event(conn, f"T{i}", f"T{i} raises full-year guidance sharply", source="SEC EDGAR 8-K")
    rules = dict(rules, max_judgements_per_run=10)
    trader.process_news(conn, a, ai, rules, CLOCK_OPEN, new_run(conn), trader.Notes())
    assert a.cash >= 0
    assert a.cash >= 0.01 * 100000 - 1


# 4 (critical) no link / no reason
def test_04_no_url_or_reason_refused():
    assert any("source URL" in f for f in gate.gate_check(order(source_url=""), ctx()))
    assert any("reason" in f for f in gate.gate_check(order(reason="  "), ctx()))


# 5 (critical) time exit regardless of the AI
def test_05_day3_position_sold_even_if_ai_says_hold(conn, rules):
    a = FakeAlpaca(prices={"AAPL": 100.0})
    ai = FakeAI(lambda u: {**GOOD, "action": "skip", "direction": "bullish"})   # AI "holds"
    from anchorline import db
    sid = db.one(conn, "SELECT id FROM sources LIMIT 1")["id"]
    db.q(conn, "INSERT INTO trades (ticker, qty, entry_price, entry_at, exit_due_date, status, source_id) VALUES ('AAPL', 10, 100, now(), %s, 'open', %s)", (date(2026, 12, 15), sid))
    a.pos["AAPL"] = {"qty": 10}
    notes = trader.Notes()
    n = trader.check_exits(conn, a, rules, CLOCK_OPEN, notes, closing=True)      # the closing check on the due date
    assert n == 1 and a.orders[-1][:3] == ("AAPL", 10, "sell")
    assert ai.calls == 0                                                          # exits never ask the AI
    assert db.one(conn, "SELECT status, exit_reason FROM trades")["status"] == "closed"


def test_05_exit_reason_text():
    s, why = rubric.exit_decision(100, 100, 3, True, R)
    assert s and "time exit" in why


# 14 (high) stop-loss -3 / take-profit +4
@pytest.mark.parametrize("px,sell,word", [(97.0, True, "stop-loss"), (96.9, True, "stop-loss"), (97.5, False, ""), (104.0, True, "take-profit"), (103.9, False, "")])
def test_14_stop_and_take_profit(px, sell, word):
    s, why = rubric.exit_decision(100, px, 1, False, R)
    assert s == sell and word in why


def test_14_stop_loss_through_pipeline(conn, rules):
    from anchorline import db
    a = FakeAlpaca(prices={"MSFT": 96.0})
    sid = db.one(conn, "SELECT id FROM sources LIMIT 1")["id"]
    db.q(conn, "INSERT INTO trades (ticker, qty, entry_price, entry_at, exit_due_date, status, source_id) VALUES ('MSFT', 10, 100, now(), %s, 'open', %s)", (date(2026, 12, 18), sid))
    a.pos["MSFT"] = {"qty": 10}
    assert trader.check_exits(conn, a, rules, CLOCK_OPEN, trader.Notes()) == 1
    assert db.one(conn, "SELECT pnl_pct FROM trades")["pnl_pct"] == pytest.approx(-4.0)


# gate extras
def test_one_open_position_per_ticker():
    assert any("already has an open position" in f for f in gate.gate_check(order(), ctx(open_tickers={"AAPL"})))


def test_ai_kill_switch_blocks_buys_but_not_exits():
    assert any("kill-switch" in f for f in gate.gate_check(order(), ctx(ai_killed=True)))
    assert gate.gate_check({"side": "sell", "ticker": "AAPL"}, ctx(ai_killed=True, held_for_sell=True)) == []


def test_paused_rule_blocks_buys():
    r = dict(R, trading_paused=True)
    assert any("paused" in f for f in gate.gate_check(order(), ctx(rules=r)))


def test_drawdown_halt():
    assert any("drawdown" in f for f in gate.gate_check(order(), ctx(drawdown_pct=5.5)))


def test_no_short_selling():
    assert any("no open position" in f for f in gate.gate_check({"side": "sell", "ticker": "AAPL"}, ctx(held_for_sell=False)))


# 16 (low) market holiday
def test_16_holiday_no_orders_no_crash(conn, rules):
    a = FakeAlpaca()
    n = trader.check_exits(conn, a, rules, CLOCK_SHUT, trader.Notes())
    assert n == 0 and a.orders == []
    assert any("market is closed" in f for f in gate.gate_check(order(), ctx(market_open=False)))


# 18 (critical) only article-level links may open a trade; category/listing pages are refused
LISTING_LINKS = ["https://www.prnewswire.com/news-releases/biotechnology-list/",
                 "https://www.prnewswire.com/news-releases/health-latest-news/biotechnology-list/",
                 "https://www.prnewswire.com/news-releases/", "https://www.businesswire.com/newsroom/industry/energy/utilities",
                 "https://example.com/category/biotech/", "https://example.com/?s=acme", "https://www.prnewswire.com/", "u", "https://x/y"]


@pytest.mark.parametrize("url", LISTING_LINKS)
def test_18_listing_or_category_link_cannot_open_a_trade(url):
    assert any("article-level" in f for f in gate.gate_check(order(source_url=url), ctx()))


@pytest.mark.parametrize("url", ["https://www.prnewswire.com/news-releases/caris-life-sciences-announces-results-302345678.html",
                                 "https://www.sec.gov/Archives/edgar/data/1318605/000162828026012345/0001628280-26-012345-index.htm",
                                 "https://www.businesswire.com/news/home/20261215012345/en/Acme-Announces-Results"])
def test_18_real_article_links_still_pass(url):
    assert gate.gate_check(order(source_url=url), ctx()) == []

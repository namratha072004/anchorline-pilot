"""Owner-approved exceptions (17 Dec 2026). Narrow on purpose: (1) deal events may be bought from 6.5; (2) a bullish, named, confident
idea scoring 6.0 to 6.99 may be bought at a small fixed size. Nothing here lowers the 7.0 bar for anything else, and nothing goes below 6.0."""
import pytest
from anchorline import trader, rubric, db, links, rules as rules_mod
from anchorline.gate import size_buy, gate_check
from anchorline.rules import DEFAULTS, BOUNDS, validate_change
from conftest import FakeAlpaca, FakeAI, GOOD, CLOCK_OPEN, add_event, new_run

WIRE = "https://www.prnewswire.com/news-releases/{}-30290{}.html"
# With a PR Newswire source (trust 0.6), fresh news, no price move and a liquid stock the code adds 4.6 points, so:
# total = 4.6 + 0.3*catalyst + 0.2*surprise
AT = {5.9: (4, 0.5), 6.0: (4, 1), 6.4: (5, 1.5), 6.5: (5, 2), 6.9: (5, 4), 7.0: (5, 4.5)}


def ai_for(total, **over):
    c, s = AT[total]
    return FakeAI(lambda u: {**GOOD, "catalyst": c, "surprise": s, "confidence": 0.8, **over})


def run(conn, rules, headline, total, source="PR Newswire", n=1, **over):
    add_event(conn, "ABCD", headline, source=source, url=WIRE.format("x" + str(n), n))
    a = FakeAlpaca(prices={"ABCD": 100.0})
    trader.process_news(conn, a, ai_for(total, **over), rules, CLOCK_OPEN, new_run(conn), trader.Notes())
    return a, db.one(conn, "SELECT * FROM decisions ORDER BY id DESC LIMIT 1")


# ---- pure rules
def test_the_normal_bar_is_unchanged():
    assert DEFAULTS["buy_threshold"] == 7.0 and DEFAULTS["position_min_pct"] == 5.0 and DEFAULTS["position_max_pct"] == 10.0
    assert rubric.position_pct(6.99, DEFAULTS) == 0 and rubric.position_pct(7.0, DEFAULTS) == 5.0


@pytest.mark.parametrize("total,deal,named,mode", [
    (7.0, False, True, "normal"), (7.0, False, False, "normal"),
    (6.5, True, True, "deal"), (6.5, True, False, "deal"), (6.99, True, True, "deal"),
    (6.49, True, True, "reduced"), (6.99, False, True, "reduced"), (6.0, False, True, "reduced"),
    (6.99, False, False, None), (6.49, True, False, None),
    (5.99, True, True, None), (5.99, False, True, None), (0.0, True, True, None),
])
def test_entry_mode_matrix_and_the_6_0_floor(total, deal, named, mode):
    assert rubric.entry_mode(total, DEFAULTS, deal, named) == mode


def test_sizes():
    assert rubric.mode_position_pct(6.5, DEFAULTS, "reduced") == 2.0
    assert rubric.mode_position_pct(6.5, DEFAULTS, "deal") == 5.0                       # 5% at the deal bar, same scale as normal
    assert rubric.mode_position_pct(9.0, DEFAULTS, "deal") == 10.0
    assert rubric.mode_position_pct(7.0, DEFAULTS, "normal") == 5.0


@pytest.mark.parametrize("headline,tier,expected", [
    ("AppLovin Submits Binding Offer to Acquire Criteo for $27.50 Per Share in Cash", "newswire", True),
    ("Acme to be Acquired by Zeta in $2.1B Definitive Merger Agreement", "newswire", True),
    ("Acme Enters Definitive Agreement to be Acquired by Zeta Capital", "SEC filing", True),
    ("Acme to Acquire Beta for $12.00 per share in cash", "company press release", True),
    ("Acme to Acquire Beta for $12.00 per share in cash", "other feed", False),           # not an SEC / company / named-wire source
    ("Cellebrite Acquires Web Intelligence Firm Vetric", "newswire", False),               # no price, no definitive agreement
    ("Acme Completes Acquisition of Beta", "newswire", False),                            # already done: priced in
    ("Monteverde & Associates PC Investigates Proposed Acquisition of Lumentum", "newswire", False),   # law-firm advert
    ("L'Oréal to Acquire 10% Stake in Giorgio Armani", "newswire", False),
    ("Acme explores a possible sale, sources say", "newswire", False),                    # rumour
])
def test_deal_classifier_is_narrow(headline, tier, expected):
    assert rubric.is_deal_event(headline, tier) is expected


def test_analyst_notes_and_bare_sec_headers_are_not_named_events():
    assert not rubric.is_named_event("Mizuho Initiates Coverage of The Trade Desk with Underperform Rating", "Alpaca news")
    assert not rubric.is_named_event("UBS Adjusts Chime Price Target to $38 From $34, Maintains Neutral", "Alpaca news")
    assert rubric.is_named_event("InMode and BTL Industries Settle Patent Infringement Litigation", "PR Newswire")


def test_exceptions_cannot_be_changed_by_email():
    for k in ("deal_buy_threshold", "reduced_buy_floor", "reduced_buy_pct"):
        assert k not in BOUNDS and validate_change(k, 1)[0] is False


def test_reduced_size_is_still_cut_to_the_cap_and_to_cash():
    qty, notional = size_buy(6.5, 100.0, 100000, 100000, 9900.0, DEFAULTS, pct_override=2.0)        # only 1% of cap room left
    assert notional <= 100 * 1.005 * 10 + 1 and notional < 1100
    qty, notional = size_buy(6.5, 100.0, 100000, 1500.0, 0.0, DEFAULTS, pct_override=2.0)            # almost no cash
    assert notional <= 500 + 1


# ---- the pipeline
def test_reduced_entry_buys_about_2_percent_and_says_why(conn, rules):
    a, d = run(conn, rules, "InMode and BTL Industries Settle Patent Infringement Litigation", 6.5, action="skip")
    assert d["action"] == "buy" and d["gate_result"] == "passed" and "Reduced-size entry (owner-approved)" in d["reason"]
    sym, qty, side, _ = a.orders[0]
    assert side == "buy" and 1500 <= qty * 100 <= 2000
    t = db.one(conn, "SELECT * FROM trades")
    assert t["exit_due_date"] and t["source_id"]                                          # normal exits still apply


def test_reduced_entry_needs_a_bullish_view(conn, rules):
    for i, over in enumerate([{"direction": "neutral"}, {"direction": "bearish"}, {"action": "sell"}]):
        a, d = run(conn, rules, f"Kodiak Sciences announces proposed public offering variant {i}", 6.5, n=i, action=over.get("action", "skip"), **{k: v for k, v in over.items() if k != "action"})
        assert a.orders == [] and d["action"] == "skip"


def test_reduced_entry_needs_the_confidence_the_source_requires(conn, rules):
    a, d = run(conn, rules, "InMode and BTL Industries Settle Patent Infringement Litigation", 6.5, action="skip", confidence=0.4)
    assert a.orders == [] and "confidence" in d["reason"]


def test_routine_analyst_note_is_never_bought_even_with_a_high_score(conn, rules):
    a, d = run(conn, rules, "Mizuho Raises Price Target on Acme to $50, Maintains Outperform", 6.9, action="skip")
    assert a.orders == [] and d["action"] == "skip"


def test_nothing_below_6_0_is_bought_not_even_a_deal(conn, rules):
    a, d = run(conn, rules, "AppLovin Submits Binding Offer to Acquire Criteo for $27.50 Per Share in Cash", 5.9)
    assert a.orders == [] and d["action"] == "skip"


def test_deal_event_at_6_5_is_bought_at_normal_size_and_labelled(conn, rules):
    a, d = run(conn, rules, "AppLovin Submits Binding Offer to Acquire Criteo for $27.50 Per Share in Cash", 6.5)
    assert d["action"] == "buy" and "Deal exception (owner-approved)" in d["reason"]
    assert 4000 <= a.orders[0][1] * 100 <= 5000                                           # 5% of $100,000, not 2%


def test_same_score_without_a_deal_is_only_a_reduced_entry(conn, rules):
    a, d = run(conn, rules, "Acme announces a new product line with named customers", 6.5, action="buy")
    assert d["action"] == "buy" and "Reduced-size entry" in d["reason"] and a.orders[0][1] * 100 <= 2000


def test_a_normal_7_0_event_is_unchanged(conn, rules):
    a, d = run(conn, rules, "Acme raises full-year guidance after earnings beat", 7.0, action="buy")
    assert d["action"] == "buy" and "owner-approved" not in d["reason"] and 4000 <= a.orders[0][1] * 100 <= 5000


# ---- link filter tightened in the same change
def test_sector_category_pages_are_not_articles_but_real_articles_still_are():
    assert not links.is_article_url("https://www.finanznachrichten.de/nachrichten-branche/pharma.htm")[0]
    assert not links.is_article_url("https://example.com/sectors/energy")[0]
    assert links.is_article_url("https://www.prnewswire.com/news-releases/acme-raises-guidance-302969247.html")[0]
    assert links.is_article_url("https://www.globenewswire.com/news-release/2026/12/16/3422578/0/en/golar-lng-closes-960-million-flng-hilli-refinancing.html")[0]
    assert links.is_article_url("https://natlawreview.com/article/doj-declines-prosecute-kodiak-gas-services-first-corporate-resolution-combining")[0]

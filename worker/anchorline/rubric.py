"""Rubric 1 (buy score), sizing, Rubric 2 exits, Rubric 3 trust. Pure functions: no I/O, fully testable.
CODE does all arithmetic; the AI only supplies catalyst and surprise (0-10)."""
from __future__ import annotations
import re
from datetime import datetime, timezone

WEIGHTS = {"catalyst": 0.30, "surprise": 0.20, "freshness": 0.15, "not_priced_in": 0.15, "source_trust": 0.10, "liquidity": 0.10}


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def freshness_score(age_hours, limit_hours=24.0):
    """<2h full score; >= limit (24h) = 0; linear in between."""
    if age_hours is None:
        return 0.0
    if age_hours <= 2:        # includes tiny negative values from clock skew
        return 10.0
    if age_hours >= limit_hours:
        return 0.0
    return round(10 * (1 - (age_hours - 2) / (limit_hours - 2)), 2)


def not_priced_in_score(move_pct):
    """Price move (in the direction of the news) since the news. <=2% high, >=5% low."""
    if move_pct is None:
        return 5.0          # unknown: neutral, not generous
    if move_pct <= 2:
        return 10.0
    if move_pct >= 5:
        return 0.0
    return round(10 * (5 - move_pct) / 3, 2)


def liquidity_score(price, avg_volume, min_price=5.0, min_volume=500000):
    if price is None or avg_volume is None or price < min_price or avg_volume < min_volume:
        return 0.0          # penny stock or thin volume: excluded
    if price >= 10 and avg_volume >= 2_000_000:
        return 10.0
    return round(clamp(5 + 5 * min((avg_volume - min_volume) / 1_500_000, 1), 5, 10), 2)


def trust_score_10(trust):
    return round(clamp(trust, 0, 1) * 10, 2)


def total_score(parts):
    """Weighted total out of 10, computed here, never taken from the AI."""
    return round(sum(WEIGHTS[k] * clamp(float(parts[k]), 0, 10) for k in WEIGHTS), 2)


def required_confidence(trust, base=0.55):
    """Less-trusted sources need more confidence from the AI (Rubric 3 -> feeds next run)."""
    return round(clamp(base + (0.9 - trust) * 0.25, 0.5, 0.8), 3)


def position_pct(score, rules):
    """5% at the threshold, scaling linearly to the cap at score 9 or more."""
    lo, hi, thr = rules["position_min_pct"], rules["position_max_pct"], rules["buy_threshold"]
    if score < thr:
        return 0.0
    top = max(9.0, thr + 0.5)
    frac = clamp((score - thr) / (top - thr), 0, 1)
    return round(min(lo + (hi - lo) * frac, hi), 3)


def age_hours(published_at, now=None):
    if published_at is None:
        return None
    now = now or datetime.now(timezone.utc)
    return (now - published_at).total_seconds() / 3600


STRONG_WORDS = ("raises guidance", "raised guidance", "raises full-year", "guidance", "beats", "exceeds", "record revenue", "record quarter", "fda approv", "approval", "approved",
                "acquire", "acquisition", "merger", "to be acquired", "definitive agreement", "contract", "award", "partnership", "buyback", "repurchase", "upgrade", "positive results",
                "phase 3", "topline", "breakthrough", "dividend increase", "special dividend", "settlement")


_ANALYST = re.compile(r"\b(upgrad\w*|downgrad\w*|price[- ]targets?|target price|initiat\w* coverage|reiterat\w*|maintains?|analysts?|ratings?|outperform|underperform|overweight|underweight)\b", re.I)
_TIER0 = re.compile(r"\b(earnings|results|quarter(ly)?|guidance|beats?|exceeds?|fda|approv\w+|clearance|acquir\w+|acquisition|merger|buyout|takeover|tender offer|definitive agreement|contracts?|awards?|awarded|phase 3|topline|breakthrough|settle\w*|buyback|repurchase|special dividend)\b", re.I)
_SEC_CATALYST_ITEMS = {"1.01", "2.01", "2.02"}      # material agreement, acquisition/disposal completed, results of operations


def catalyst_tier(headline, source):
    """Ordering only (NEVER a buy/skip decision). 0 = judge first: earnings, FDA approvals, M&A, contracts/awards, SEC 8-K items 1.01/2.01/2.02.
    1 = ordinary news. 2 = other bare SEC item headers (exec changes, Reg FD). 3 = routine analyst rating/price-target notes: judged last."""
    h = headline or ""
    if str(source).startswith("SEC"):
        return 0 if set(re.findall(r"Item (\d\.\d\d)", h)) & _SEC_CATALYST_ITEMS else 2
    if _ANALYST.search(h):
        return 3
    return 0 if _TIER0.search(h) else 1


def catalyst_hint(headline, source):
    """Multiplier form of the tier, used inside a tier to order by trust x freshness."""
    return {0: 3.0, 1: 1.0, 2: 0.3, 3: 0.1}[catalyst_tier(headline, source)]


# ---- Rubric 2: exits (code-enforced, not AI)
def exit_decision(entry_price, price, trading_days_elapsed, due_date_reached, rules):
    """Return (should_sell, reason). Order: time, stop-loss, take-profit."""
    if due_date_reached:
        return True, f"time exit: hold limit of {rules['hold_days']} trading days reached"
    chg = (price - entry_price) / entry_price * 100
    if chg <= -rules["stop_loss_pct"]:
        return True, f"stop-loss: {chg:.2f}% from entry (limit -{rules['stop_loss_pct']}%)"
    if chg >= rules["take_profit_pct"]:
        return True, f"take-profit: +{chg:.2f}% from entry (target +{rules['take_profit_pct']}%)"
    return False, ""


# ---- Rubric 3: source trust learner
def outcome_signal(pnl_pct):
    if pnl_pct > 0.5:
        return 1
    if pnl_pct < -0.5:
        return -1
    return 0


def new_trust(old, signal, weight=0.2):
    """Smoothed step (~20% weight per trade) toward 1.0 for a win, 0.2 for a loss, unchanged for flat. Clamped 0.2..1.0."""
    target = {1: 1.0, -1: 0.2, 0: old}[signal]
    return round(clamp(old + weight * (target - old), 0.2, 1.0), 4)


# ---- Owner-approved exceptions (17 Dec 2026). Pure functions so they can be tested and audited.
_DEAL_VERB = re.compile(r"\b(to (be )?acquire[ds]?|agrees? to (be )?(acquire|buy|merge)|to be acquired|to merge|merger agreement|definitive (merger )?agreement|definitive agreement to|buyout|take[- ]private|business combination agreement)\b", re.I)
_PER_SHARE = re.compile(r"\$\s?\d[\d,]*(\.\d+)?\s*(in cash )?(per|a|/)\s?share|per[- ]share", re.I)
_DEFINITIVE = re.compile(r"\b(definitive (merger |buyout |acquisition )?agreement|merger agreement|agreement to be acquired|to be acquired by|take[- ]private)\b", re.I)
_NOT_A_DEAL = re.compile(r"\b(completes?|completed|closes?|closing of|closed|investigat|class action|shareholder alert|law firm|reminds?|alert|stake|completion|postpones?|approves?)\b|\b(LLP|P\.?C\.?|Esq)\b", re.I)
DEAL_SOURCE_TIERS = ("SEC filing", "company press release", "newswire")


def is_deal_event(headline, tier):
    """True only for (a) a cash acquisition OFFER with a stated per-share price, or (b) a DEFINITIVE merger/buyout agreement,
    from an SEC filing, a company release or a named newswire. Completed deals, law-firm 'investigations', stakes and rumours are not deals."""
    h = headline or ""
    if tier not in DEAL_SOURCE_TIERS or _NOT_A_DEAL.search(h) or not _DEAL_VERB.search(h):
        return False
    return bool(_PER_SHARE.search(h)) or bool(_DEFINITIVE.search(h))


def entry_mode(total, rules, deal, named_event):
    """How a bullish idea may be bought. 'normal' (>= buy_threshold), 'deal' (deal event >= deal_buy_threshold, normal sizing),
    'reduced' (floor <= score < buy_threshold with a named event, small fixed size) or None (skip). Never below reduced_buy_floor."""
    thr = rules["buy_threshold"]
    if total >= thr:
        return "normal"
    if deal and total >= min(thr, rules["deal_buy_threshold"]):
        return "deal"
    if named_event and rules["reduced_buy_floor"] <= total < thr:
        return "reduced"
    return None


def is_named_event(headline, source):
    """A specific named event: not a routine analyst rating/price-target note (tier 3) and not a bare SEC item header (tier 2)."""
    return catalyst_tier(headline, source) in (0, 1)


def mode_position_pct(total, rules, mode):
    if mode == "reduced":
        return float(rules["reduced_buy_pct"])
    if mode == "deal":
        return position_pct(total, {**rules, "buy_threshold": rules["deal_buy_threshold"]})
    return position_pct(total, rules)

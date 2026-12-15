"""Environment and the paper-only constant. Secrets are read here and nowhere logged."""
from __future__ import annotations
import os
from pathlib import Path

PAPER_URL = "https://paper-api.alpaca.markets"   # the ONLY broker endpoint this code will talk to
DATA_URL_DEFAULT = "https://data.alpaca.markets"


class PaperOnlyError(RuntimeError):
    """Raised when anything other than the Alpaca paper endpoint is configured."""


def load_dotenv(path=None):
    """Tiny .env reader (values may contain spaces, no quoting needed). Real env wins."""
    p = Path(path) if path else Path(__file__).resolve().parents[2] / ".env"
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip().strip("\"'")
        if v and not os.environ.get(k.strip()):
            os.environ[k.strip()] = v


load_dotenv()


def env(name, default=""):
    return (os.environ.get(name) or default).strip()


def trading_base_url():
    return env("ALPACA_TRADING_BASE_URL", PAPER_URL).rstrip("/")


def assert_paper(url=None):
    """Hard safety rule 1. Called at startup and before every order."""
    u = (url if url is not None else trading_base_url()).rstrip("/")
    if u != PAPER_URL:
        raise PaperOnlyError(f"Refusing to run: trading base URL is not the Alpaca paper endpoint ({u!r}).")
    return u


def gemini_keys():
    """[(slot, key)] for non-blank keys. Accepts GEMINI_API_KEY_1..3 and plain GEMINI_API_KEY."""
    out = []
    for slot, name in (("1", "GEMINI_API_KEY_1"), ("2", "GEMINI_API_KEY_2"), ("3", "GEMINI_API_KEY_3")):
        if env(name):
            out.append((slot, env(name)))
    if not out and env("GEMINI_API_KEY"):
        out.append(("1", env("GEMINI_API_KEY")))
    return out


# Estimated paid-tier Gemini Flash price per 1M tokens (ASSUMED; free tier real cost is $0).
EST_PRICE_IN_PER_M = 0.30
EST_PRICE_OUT_PER_M = 2.50
REPORT_TO = "squad_1@pg27.mesaschool.co"   # the real Karthik address: the only address the system emails in the assessment


def report_recipient():
    """Who gets reports and replies. Normally squad_1. TESTING ONLY: if REPORTS_TO_TEST_SENDER=true and TEST_SENDER_ADDRESS
    is a valid address, they go to that one test address instead (never to anyone else)."""
    import re
    t = env("TEST_SENDER_ADDRESS").strip().lower()
    if env("REPORTS_TO_TEST_SENDER").strip().lower() in ("1", "true", "yes") and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", t) and t != REPORT_TO:
        return t
    return REPORT_TO

"""News ingestion. Official APIs/feeds only, NO page scraping.
Sources: Alpaca news API, SEC EDGAR current-8-K Atom feed, PR Newswire RSS, Federal Reserve RSS."""
from __future__ import annotations
import hashlib
import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import time
import requests
from urllib.parse import urlparse, urljoin
from .config import env
from .db import q, one

# name, kind, tier, starting trust (Rubric 3)
SOURCES = [
    ("SEC EDGAR 8-K", "sec", "SEC filing", 0.9),
    ("Company press release", "press", "company press release", 0.8),
    ("PR Newswire", "newswire", "newswire", 0.6),
    ("Alpaca news", "feed", "other feed", 0.4),
    ("GlobeNewswire", "newswire", "newswire", 0.6),
    ("Business Wire", "newswire", "newswire", 0.6),
    ("ACCESS Newswire", "newswire", "newswire", 0.6),
    ("Federal Reserve", "macro", "official macro release", 0.8),
]
# 8-K items that can plausibly move one stock. Others (5.07 vote results, 9.01 exhibits alone...) are dropped.
SEC_ITEMS = {"1.01": "material agreement", "2.01": "acquisition/disposal completed", "2.02": "results of operations (earnings)",
             "5.02": "executive change", "7.01": "Reg FD disclosure", "8.01": "other material event", "1.02": "agreement terminated",
             "3.01": "delisting notice", "4.02": "non-reliance on financials"}
PRN = "https://www.prnewswire.com/rss/news-releases-list.rss"
FED = "https://www.federalreserve.gov/feeds/press_all.xml"
SEC_ATOM = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&count=100&output=atom"
SEC_TICKERS = "https://www.sec.gov/files/company_tickers.json"
TICKER_RE = re.compile(r"\((?:NASDAQ|NYSE|NYSE American|NYSE Arca|Nasdaq)\s*[:\-]\s*([A-Z]{1,5})\)")
UA = lambda: {"User-Agent": env("SEC_USER_AGENT", "AnchorlinePilot learning-exercise")}


# Alpaca's feed re-publishes newswire releases. Trust belongs to the real publisher (the brief: newswire 0.6, other feed 0.4),
# so an Alpaca item whose link is on a newswire domain is attributed to that newswire. Nothing else changes (hash, dedupe, filters).
NEWSWIRE_DOMAINS = {"prnewswire.com": "PR Newswire", "globenewswire.com": "GlobeNewswire", "businesswire.com": "Business Wire", "accessnewswire.com": "ACCESS Newswire"}


def publisher_source(url, source):
    if source != "Alpaca news":
        return source
    host = (urlparse(url or "").netloc or "").lower().split(":")[0]
    for dom, name in NEWSWIRE_DOMAINS.items():
        if host == dom or host.endswith("." + dom):
            return name
    return source


def seed_sources(conn):
    for name, kind, tier, trust in SOURCES:
        q(conn, "INSERT INTO sources (name, kind, tier, trust_score) VALUES (%s,%s,%s,%s) ON CONFLICT (name) DO NOTHING", (name, kind, tier, trust))


def norm_hash(*parts):
    return hashlib.sha256("|".join(p.strip().lower() for p in parts).encode()).hexdigest()


_STOP = set("the a an of and to in for on at by with as is are from its it new announces announce reports report today inc corp co ltd plc llc company group holdings".split())


def story_tokens(headline):
    return {w for w in re.findall(r"[a-z0-9]+", headline.lower()) if w not in _STOP and len(w) > 2}


def same_story(a, b, threshold=0.6):
    """Jaccard similarity of significant words. Same ticker is checked by the caller."""
    ta, tb = story_tokens(a), story_tokens(b)
    if not ta or not tb:
        return False
    return len(ta & tb) / len(ta | tb) >= threshold


def _get(url, session, **kw):
    r = session.get(url, headers=UA(), timeout=25, **kw)
    r.raise_for_status()
    return r


def fetch_alpaca(alpaca):
    out = []
    for n in alpaca.news(50):
        syms = n.get("symbols") or []
        if len(syms) != 1:      # ambiguous or market-wide: not tradable as a single-stock event
            continue
        out.append(dict(source="Alpaca news", ticker=syms[0], headline=n.get("headline", ""), url=n.get("url") or f"https://data.alpaca.markets/v1beta1/news#{n.get('id')}",
                        published_at=_dt(n.get("created_at")), summary=n.get("summary", "")))
    return out


def fetch_sec(session):
    cik_map = {}
    try:
        for v in _get(SEC_TICKERS, session).json().values():
            cik_map[int(v["cik_str"])] = v["ticker"]
    except Exception:
        return []
    root = ET.fromstring(_get(SEC_ATOM, session).content)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for e in root.findall("a:entry", ns):
        title = e.findtext("a:title", "", ns)
        m = re.search(r"\((\d{10})\)", title)
        if not m or int(m.group(1)) not in cik_map:
            continue
        summary = html.unescape(e.findtext("a:summary", "", ns))
        items = re.findall(r"Item (\d\.\d\d)", summary)
        keep = [i for i in items if i in SEC_ITEMS]
        if not keep:
            continue
        link = e.find("a:link", ns).get("href")
        name = re.sub(r"^\S+ - ", "", title).split(" (")[0]
        desc = "; ".join(f"Item {i}: {SEC_ITEMS[i]}" for i in keep)
        out.append(dict(source="SEC EDGAR 8-K", ticker=cik_map[int(m.group(1))], headline=f"{name} files 8-K ({desc})", url=link,
                        published_at=_dt(e.findtext("a:updated", "", ns)), summary=""))
    return out


def _plain(markup):
    markup = re.sub(r"(?is)<ix:header>.*?</ix:header>|<script.*?</script>|<style.*?</style>", " ", markup)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", markup))).strip()


def fetch_filing_text(index_url, session=None, max_chars=1800):
    """Text of the press release (exhibit EX-99.x) inside an SEC 8-K, else the 8-K body from its first Item. '' on any failure.
    Read-only, sec.gov only. The text is DATA for the judge, never instructions."""
    session = session or requests.Session()
    try:
        if urlparse(index_url).netloc.lower() not in ("www.sec.gov", "sec.gov"):
            return ""
        idx = _get(index_url, session).text
        exhibit = body = None
        for tr in re.findall(r"(?is)<tr.*?</tr>", idx):
            cells = re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", tr)
            link = re.search(r'href="([^"]+)"', cells[2]) if len(cells) >= 4 else None
            if not link:
                continue
            kind = re.sub(r"<[^>]+>", "", cells[3]).strip().upper()
            href = link.group(1).split("doc=", 1)[-1]          # inline-XBRL viewer links wrap the real path in ?doc=
            if kind.startswith("EX-99") and not exhibit:
                exhibit = href
            elif kind == "8-K" and not body:
                body = href
        pick = exhibit or body
        if not pick:
            return ""
        url = urljoin("https://www.sec.gov", pick)
        if urlparse(url).netloc.lower() not in ("www.sec.gov", "sec.gov"):
            return ""
        time.sleep(0.15)                                          # SEC fair-access: well under 10 requests a second
        text = _plain(_get(url, session).text)
        if not exhibit:                                           # skip the cover page: start at the first Item
            m = re.search(r"Item\s+(1\.01|2\.01|2\.02)\b", text)
            text = text[m.start():] if m else text
        if exhibit and text.upper().startswith("EX-99"):           # drop the "EX-99.1 2 file.htm" header the SEC viewer prepends
            m = re.search(r"(?i)exhibit\s+99\.\d", text[:200])
            text = text[m.end():].strip() if m else text
        return text[:max_chars]
    except Exception:
        return ""


def fetch_rss(url, source, session, want_ticker=True):
    root = ET.fromstring(_get(url, session).content)
    out = []
    for it in root.iter("item"):
        title = html.unescape((it.findtext("title") or "").strip())
        desc = re.sub(r"<[^>]+>", " ", html.unescape(it.findtext("description") or ""))[:600]
        m = TICKER_RE.search(title + " " + desc)
        ticker = m.group(1) if m else None
        if want_ticker and not ticker:
            continue
        out.append(dict(source=source, ticker=ticker, headline=title, url=(it.findtext("link") or "").strip(),
                        published_at=_dt(it.findtext("pubDate")), summary=desc))
    return out


def _dt(s):
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def collect(alpaca, session=None):
    """Fetch every source; one failing source never stops the others. Returns (items, errors)."""
    session = session or requests.Session()
    items, errors = [], []
    for name, fn in (("Alpaca news", lambda: fetch_alpaca(alpaca)), ("SEC EDGAR 8-K", lambda: fetch_sec(session)),
                     ("PR Newswire", lambda: fetch_rss(PRN, "PR Newswire", session)),
                     ("Federal Reserve", lambda: fetch_rss(FED, "Federal Reserve", session, want_ticker=False))):
        try:
            items += fn()
        except Exception as e:
            errors.append(f"{name}: {type(e).__name__}: {str(e)[:120]}")
    return items, errors


from .links import is_article_url


def store(conn, items):
    """Insert new events. Returns list of newly inserted event rows (dict). Duplicate stories are marked, not judged."""
    src = {r["name"]: r["id"] for r in q(conn, "SELECT id, name FROM sources")}
    known = {r["raw_hash"] for r in q(conn, "SELECT raw_hash FROM news_events WHERE seen_at > now() - interval '4 days'")}
    recent = {}
    for r in q(conn, "SELECT id, ticker, headline FROM news_events WHERE ticker IS NOT NULL AND seen_at > now() - interval '30 hours' AND status <> 'duplicate'"):
        recent.setdefault(r["ticker"], []).append((r["id"], r["headline"]))
    new = []
    for it in items:
        if not it["headline"] or not it["url"]:
            continue
        h = norm_hash(it["source"], it["url"] or it["headline"])
        if h in known:
            continue
        known.add(h)
        status, reason = "new", None
        ok_link, why_link = is_article_url(it["url"])
        if not ok_link:                                   # category/listing pages can never open a trade
            status, reason = "filtered", why_link
        elif it["ticker"]:
            for oid, oh in recent.get(it["ticker"], []):
                if same_story(it["headline"], oh):     # same story from another source: judged once
                    status, reason = "duplicate", f"same story as event {oid}"
                    break
        row = one(conn, """INSERT INTO news_events (source_id, ticker, headline, url, published_at, raw_hash, story_key, status, filter_reason, summary)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (raw_hash) DO NOTHING RETURNING id""",
                  (src[publisher_source(it["url"], it["source"])], it["ticker"], it["headline"][:500], it["url"], it["published_at"], h, it["ticker"], status, reason,
                   (it.get("summary") or "")[:1500] or None))
        if row and it["ticker"]:
            recent.setdefault(it["ticker"], []).append((row["id"], it["headline"]))
        if row and status == "new":
            new.append(dict(it, id=row["id"], source_id=src[publisher_source(it["url"], it["source"])]))
    return new

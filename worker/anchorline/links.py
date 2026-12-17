"""Article-level link check. A trade may only be opened by a link that opens ONE specific article, filing or release.
Category, tag, search and listing pages (for example prnewswire.com/news-releases/biotechnology-list/) are refused:
they show whatever is newest today, so they cannot prove why a trade was made."""
from __future__ import annotations
import re
from urllib.parse import urlsplit, parse_qs

LISTING_SEGMENTS = {"category", "categories", "tag", "tags", "topic", "topics", "search", "list", "lists", "feed", "rss", "sitemap", "index", "all", "latest", "page", "branche", "nachrichten-branche", "sector", "sectors", "industry", "industries"}
ARTICLE_EXT = re.compile(r"\.(html?|php|aspx?|shtml)$", re.I)


def is_article_url(url):
    """(ok, reason). Conservative: when unsure it says no, because a skipped trade is safer than an unprovable one."""
    try:
        u = urlsplit((url or "").strip())
    except ValueError:
        return False, "link is not a valid URL"
    if u.scheme not in ("http", "https") or not u.netloc or "." not in u.netloc:
        return False, "link is not an http(s) web address"
    segs = [s for s in u.path.split("/") if s]
    if not segs:
        return False, "link is a site home page, not an article"
    q = parse_qs(u.query)
    if any(k in q for k in ("s", "q", "query", "search", "tag", "category", "cat", "topic")):
        return False, "link is a search/category query, not an article"
    low = [s.lower() for s in segs]
    last = low[-1]
    if last in LISTING_SEGMENTS or last.endswith(("-list", "-lists", "_list")) or any(s in ("category", "categories", "tag", "tags", "topic", "topics", "search") for s in low[:-1]):
        return False, "link is a category/listing page, not an article"
    stem = ARTICLE_EXT.sub("", last)
    if ARTICLE_EXT.search(last) and "-" not in stem and not re.search(r"\d", stem) and len(stem) <= 20:
        return False, "link looks like a section page (a short one-word file name), not an article"
    if any(s in LISTING_SEGMENTS for s in low[:-1] if s in ("branche", "nachrichten-branche", "sector", "sectors", "industry", "industries")) and not re.search(r"\d{5,}", last):
        return False, "link is under a sector/industry listing, not an article"
    host = u.netloc.lower()
    if host.endswith("prnewswire.com"):
        # article: /news-releases/<slug>-<id>.html ; everything else under it is a listing
        if not re.search(r"-\d{6,}\.html?$", last):
            return False, "PR Newswire link is not an individual release (no release id)"
        return True, ""
    if host.endswith("sec.gov"):
        # a filing: .../Archives/edgar/data/<cik>/<accession>/... (index page of ONE filing or its documents)
        return (True, "") if "archives" in low and re.search(r"\d{10}", "".join(low)) else (False, "SEC link is not a specific filing")
    # generic: the last segment must look like one article: a file name, a long id, or a headline slug
    if ARTICLE_EXT.search(last) or re.search(r"\d{5,}", last) or last.count("-") >= 2 or any(re.fullmatch(r"\d{5,}", s) for s in low):
        return True, ""
    return False, "link does not point to one specific article"

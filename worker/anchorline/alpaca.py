"""Alpaca PAPER trading + market data. Every order path calls assert_paper() first."""
from __future__ import annotations
import math
import time
from datetime import datetime, timedelta, timezone, date
import requests
from .config import assert_paper, env, trading_base_url, DATA_URL_DEFAULT


class AlpacaError(RuntimeError):
    pass


class Alpaca:
    def __init__(self, session=None):
        self.base = assert_paper()                      # refuse to even construct against a non-paper URL
        self.data = env("ALPACA_DATA_BASE_URL", DATA_URL_DEFAULT).rstrip("/")
        self.h = {"APCA-API-KEY-ID": env("ALPACA_KEY_ID"), "APCA-API-SECRET-KEY": env("ALPACA_SECRET_KEY")}
        self.s = session or requests.Session()
        self._cal = {}

    def _req(self, method, url, retries=2, **kw):
        last = None
        for i in range(retries + 1):
            try:
                r = self.s.request(method, url, headers=self.h, timeout=20, **kw)
                if r.status_code in (429, 500, 502, 503, 504) and i < retries:
                    time.sleep(1.5 * (i + 1)); continue
                if r.status_code >= 400:
                    raise AlpacaError(f"Alpaca {method} {url.split('?')[0]} -> {r.status_code}: {r.text[:200]}")
                return r.json() if r.text else {}
            except requests.RequestException as e:
                last = e
                if i < retries:
                    time.sleep(1.5 * (i + 1)); continue
        raise AlpacaError(f"Alpaca network error: {last}")

    # ---- account / clock / calendar
    def account(self):
        return self._req("GET", f"{self.base}/v2/account")

    def clock(self):
        return self._req("GET", f"{self.base}/v2/clock")

    def positions(self):
        return self._req("GET", f"{self.base}/v2/positions")

    def calendar(self, start, end):
        key = (start, end)
        if key not in self._cal:
            self._cal[key] = self._req("GET", f"{self.base}/v2/calendar", params={"start": start.isoformat(), "end": end.isoformat()})
        return self._cal[key]

    def trading_days_after(self, d, n):
        """The date that is n trading days after d (Alpaca calendar handles holidays)."""
        days = [date.fromisoformat(c["date"]) for c in self.calendar(d, d + timedelta(days=n * 3 + 14))]
        later = [x for x in days if x > d]
        if len(later) < n:
            raise AlpacaError("calendar too short")
        return later[n - 1]

    # ---- market data
    def snapshot(self, sym):
        return self._req("GET", f"{self.data}/v2/stocks/{sym}/snapshot", params={"feed": "iex"})

    def last_price(self, sym):
        s = self.snapshot(sym)
        p = (s.get("latestTrade") or {}).get("p") or (s.get("dailyBar") or {}).get("c")
        if not p:
            raise AlpacaError(f"no price for {sym}")
        return float(p), s

    def daily_bars(self, sym, days=25):
        # SIP (consolidated) daily bars are allowed on the free plan when older than 15 min.
        end = (datetime.now(timezone.utc) - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
        start = (datetime.now(timezone.utc) - timedelta(days=days * 2)).strftime("%Y-%m-%d")
        d = self._req("GET", f"{self.data}/v2/stocks/{sym}/bars", params={"timeframe": "1Day", "start": start, "end": end, "limit": days, "feed": "sip", "adjustment": "raw"})
        return d.get("bars") or []

    def price_at(self, sym, when):
        """Close of the last 1-minute bar at/before `when` (IEX). None if unavailable."""
        start = (when - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        end = (when + timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            d = self._req("GET", f"{self.data}/v2/stocks/{sym}/bars", params={"timeframe": "1Min", "start": start, "end": end, "limit": 100, "feed": "iex"})
        except AlpacaError:
            return None
        bars = d.get("bars") or []
        return float(bars[-1]["c"]) if bars else None

    def news(self, limit=50):
        d = self._req("GET", f"{self.data}/v1beta1/news", params={"limit": limit, "sort": "desc", "include_content": "false"})
        return d.get("news") or []

    # ---- orders (paper only)
    def place_market(self, sym, qty, side, client_order_id):
        assert_paper(self.base)
        assert_paper(trading_base_url())
        if qty <= 0:
            raise AlpacaError("qty must be positive")
        body = {"symbol": sym, "qty": str(int(qty)), "side": side, "type": "market", "time_in_force": "day", "client_order_id": client_order_id}
        try:
            return self._req("POST", f"{self.base}/v2/orders", retries=0, json=body)
        except AlpacaError as e:
            if "client_order_id must be unique" in str(e) or "422" in str(e) and "unique" in str(e):
                return self._req("GET", f"{self.base}/v2/orders:by_client_order_id", params={"client_order_id": client_order_id})
            raise

    def wait_fill(self, order_id, seconds=40):
        end = time.time() + seconds
        o = {}
        while time.time() < end:
            o = self._req("GET", f"{self.base}/v2/orders/{order_id}")
            if o.get("status") in ("filled", "canceled", "expired", "rejected"):
                return o
            time.sleep(2)
        return o

    def cancel(self, order_id):
        try:
            self._req("DELETE", f"{self.base}/v2/orders/{order_id}", retries=0)
        except AlpacaError:
            pass


def shares_for(notional, price):
    return int(math.floor(notional / price)) if price > 0 else 0

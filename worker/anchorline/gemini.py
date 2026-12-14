"""Gemini Flash client (REST). Structured JSON out, key failover, capped retries, every call logged to ai_calls.
No tools, no agent loop: one prompt in, one JSON object out."""
from __future__ import annotations
import json
import re
import time
import requests
from .config import gemini_keys, env, EST_PRICE_IN_PER_M, EST_PRICE_OUT_PER_M
from .db import q

API = "https://generativelanguage.googleapis.com/v1beta"
FALLBACK_MODEL = "gemini-3.7-flash"      # used only if the live model list cannot be read; see docs/COST.md
MAX_ATTEMPTS = 4                          # hard cap on tries per logical call (across keys)


class AIUnavailable(RuntimeError):
    """No key, quota exhausted on all keys, or repeated failure. Caller must degrade to 'no trade' and say why."""


def pick_flash(model_names):
    """Highest-version stable Flash model: gemini-<ver>-flash (no lite/preview/image/tts/live)."""
    best, bv = None, -1.0
    for n in model_names:
        m = re.fullmatch(r"(?:models/)?(gemini-(\d+(?:\.\d+)?)-flash)", n)
        if m and float(m.group(2)) > bv:
            best, bv = m.group(1), float(m.group(2))
    return best


class Gemini:
    def __init__(self, conn, run_id=None, session=None):
        self.conn, self.run_id = conn, run_id
        self.s = session or requests.Session()
        self.keys = gemini_keys()
        self.model = env("GEMINI_MODEL") or None
        self.dead_slots = set()          # slots that hit quota/auth this run

    def _discover(self):
        if self.model:
            return self.model
        for slot, key in self.keys:
            try:
                r = self.s.get(f"{API}/models", headers={"x-goog-api-key": key}, params={"pageSize": 200}, timeout=20)
                if r.ok:
                    names = [m["name"] for m in r.json().get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
                    self.model = pick_flash(names)
                    if self.model:
                        return self.model
            except requests.RequestException:
                pass
        self.model = FALLBACK_MODEL
        return self.model

    def _log(self, purpose, slot, tin, tout, ok, error=None):
        cost = (tin or 0) / 1e6 * EST_PRICE_IN_PER_M + (tout or 0) / 1e6 * EST_PRICE_OUT_PER_M
        q(self.conn, "INSERT INTO ai_calls (run_id, purpose, model, key_slot, input_tokens, output_tokens, est_cost_usd, ok, error) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
          (self.run_id, purpose, self.model, slot, tin or 0, tout or 0, round(cost, 6), ok, (error or "")[:300] or None))

    def generate_json(self, purpose, system, user, schema):
        """Return parsed dict. Raises AIUnavailable when no answer can be obtained."""
        if not self.keys:
            raise AIUnavailable("no Gemini API key is set")
        model = self._discover()
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json", "responseSchema": schema}}
        attempts, last = 0, "no attempt"
        for slot, key in self.keys:
            if slot in self.dead_slots:
                continue
            while attempts < MAX_ATTEMPTS:
                attempts += 1
                try:
                    r = self.s.post(f"{API}/models/{model}:generateContent", headers={"x-goog-api-key": key}, json=body, timeout=60)
                except requests.RequestException as e:
                    last = f"network: {type(e).__name__}"
                    self._log(purpose, slot, 0, 0, False, last)
                    time.sleep(2 * attempts); continue
                if r.status_code == 200:
                    d = r.json()
                    u = d.get("usageMetadata", {})
                    tin = u.get("promptTokenCount", 0)
                    tout = u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)
                    try:
                        text = d["candidates"][0]["content"]["parts"][0]["text"]
                        obj = json.loads(text)
                        self._log(purpose, slot, tin, tout, True)
                        return obj
                    except (KeyError, IndexError, ValueError) as e:
                        last = f"bad JSON from model: {type(e).__name__}"
                        self._log(purpose, slot, tin, tout, False, last)
                        continue          # counts against the cap, then retry
                last = f"HTTP {r.status_code}: {r.text[:150]}"
                self._log(purpose, slot, 0, 0, False, last)
                if r.status_code in (401, 403, 429) or (r.status_code == 400 and "API key" in r.text):
                    if r.status_code == 429 and attempts < MAX_ATTEMPTS and "per minute" in r.text.lower():
                        time.sleep(8); continue      # per-minute limit: one patient retry on the same key
                    self.dead_slots.add(slot)        # quota/auth: fail over to the next key
                    break
                if r.status_code >= 500:
                    time.sleep(2 * attempts); continue
                break                                 # other 4xx: not retryable
        raise AIUnavailable(last)

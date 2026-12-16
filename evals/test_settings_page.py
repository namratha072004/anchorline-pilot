"""The dashboard Settings page lists the rules by hand (web/lib/settings_meta.ts).
These checks stop it drifting from the code: every rule is listed, defaults match, and a rule shows
"email may set" exactly when the worker's BOUNDS allows an email to change it."""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "worker"))
from anchorline.rules import BOUNDS, DEFAULTS  # noqa: E402

TS = (pathlib.Path(__file__).resolve().parents[1] / "web" / "lib" / "settings_meta.ts").read_text()
ITEM = re.compile(r'\{ key: "(\w+)",.*?def: (.*?)(?:, email: "([^"]*)")? \},?\s*$', re.M)


def items():
    return {m.group(1): (json.loads(m.group(2)), m.group(3)) for m in ITEM.finditer(TS)}


def test_every_rule_is_listed_and_nothing_extra():
    assert set(items()) == set(DEFAULTS), (set(DEFAULTS) ^ set(items()))


def test_defaults_shown_match_the_code():
    for k, (d, _) in items().items():
        assert d == DEFAULTS[k], f"{k}: page says {d!r}, code says {DEFAULTS[k]!r}"


def test_email_label_only_on_rules_an_email_may_change():
    for k, (_, email) in items().items():
        assert bool(email) == (k in BOUNDS), f"{k}: email label {email!r} but in BOUNDS={k in BOUNDS}"


def test_window_rules_are_not_email_changeable():
    assert "window_end_date" not in BOUNDS and "last_buy_utc_on_window_end" not in BOUNDS

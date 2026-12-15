"""Fill secret values into .env by typing them in the terminal (nothing is printed or sent anywhere).
Run:  python3 scripts/set_env.py      Press Enter to skip a value."""
import getpass
import re
from pathlib import Path

p = Path(__file__).resolve().parents[1] / ".env"
s = p.read_text()
for k, secret in [("GMAIL_ADDRESS", False), ("GMAIL_APP_PASSWORD", True), ("GEMINI_API_KEY_2", True), ("GEMINI_API_KEY_3", True), ("TEST_SENDER_ADDRESS", False)]:
    v = (getpass.getpass(f"{k} (Enter to skip): ") if secret else input(f"{k} (Enter to skip): ")).strip()
    v = "".join(v.split())          # remove any spaces or line breaks from copying
    if v:
        if not re.search(rf"^{k}=", s, flags=re.M):
            s = s.rstrip("\n") + f"\n{k}=\n"
        s = re.sub(rf"^{k}=.*$", lambda m: f"{k}={v}", s, flags=re.M)
        print(f"  {k} saved ({len(v)} characters)")
p.write_text(s)
print("done")

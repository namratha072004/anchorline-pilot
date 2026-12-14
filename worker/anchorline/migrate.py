from __future__ import annotations
import sys
from pathlib import Path
from .db import connect, q
from .rules import seed_defaults
from .news import seed_sources


def main():
    conn = connect()
    for f in sorted((Path(__file__).resolve().parents[1] / "migrations").glob("*.sql")):
        with conn.cursor() as cur:
            cur.execute(f.read_text())
        print("applied", f.name)
    seed_sources(conn)
    seed_defaults(conn)
    print("tables:", sorted(r["table_name"] for r in q(conn, "SELECT table_name FROM information_schema.tables WHERE table_schema='public'")))


if __name__ == "__main__":
    sys.exit(main())

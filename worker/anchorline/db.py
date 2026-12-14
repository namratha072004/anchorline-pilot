from __future__ import annotations
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from .config import env


def connect(autocommit=True):
    url = env("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    # prepare_threshold=None: the Neon pooler (pgbouncer) does not support prepared statements.
    return psycopg.connect(url, autocommit=autocommit, row_factory=dict_row, prepare_threshold=None)


def q(conn, sql, params=None):
    with conn.cursor() as cur:
        cur.execute(sql, params or ())
        return cur.fetchall() if cur.description else []


def one(conn, sql, params=None):
    r = q(conn, sql, params)
    return r[0] if r else None


def j(v):
    return Jsonb(v)

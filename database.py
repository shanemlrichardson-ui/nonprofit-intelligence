import hashlib
import os
import sqlite3

import pandas as pd

from settings import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS organizations(ein TEXT PRIMARY KEY, name TEXT, city TEXT, state TEXT, zip TEXT,
  ntee TEXT, subsection TEXT, foundation_code TEXT, org_type TEXT, bmf_assets REAL, bmf_revenue REAL,
  score INTEGER DEFAULT 0, tier TEXT DEFAULT 'C', source TEXT);
CREATE TABLE IF NOT EXISTS financials(ein TEXT PRIMARY KEY, tax_year INTEGER, assets REAL, revenue REAL,
  inv_income REAL, investments REAL, cash REAL, endowment REAL, updated TEXT);
CREATE TABLE IF NOT EXISTS watchlist(ein TEXT PRIMARY KEY, priority TEXT, status TEXT, notes TEXT, added TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT, ein TEXT, author TEXT, body TEXT, created TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS imports(id INTEGER PRIMARY KEY AUTOINCREMENT, file_name TEXT, import_date TEXT,
  records INTEGER, status TEXT, state TEXT, source TEXT);
CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, pw_hash TEXT, salt TEXT, role TEXT);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX IF NOT EXISTS ix_org_name ON organizations(name COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS ix_org_state ON organizations(state);
CREATE INDEX IF NOT EXISTS ix_org_ntee ON organizations(ntee);
CREATE INDEX IF NOT EXISTS ix_org_zip ON organizations(zip);
CREATE INDEX IF NOT EXISTS ix_org_type ON organizations(org_type);
CREATE INDEX IF NOT EXISTS ix_org_score ON organizations(score);
CREATE INDEX IF NOT EXISTS ix_org_assets ON organizations(bmf_assets);
CREATE INDEX IF NOT EXISTS ix_fin_assets ON financials(assets);
CREATE INDEX IF NOT EXISTS ix_notes_ein ON notes(ein);
"""


def connect():
    c = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    return c


def _hash(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()


def add_user(c, user, pw, role):
    salt = os.urandom(16).hex()
    c.execute("INSERT OR REPLACE INTO users VALUES(?,?,?,?)", (user, _hash(pw, salt), salt, role))
    c.commit()


def init(c):
    c.executescript(SCHEMA)


def verify(c, user, pw):
    r = c.execute("SELECT pw_hash, salt, role FROM users WHERE username=?", (user,)).fetchone()
    return r[2] if r and _hash(pw, r[1]) == r[0] else None


def q(c, sql, params=()):
    return pd.read_sql_query(sql, c, params=list(params))


def run(c, sql, params=()):
    c.execute(sql, params)
    c.commit()


def get_setting(c, key, default=None):
    r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r[0] if r else default


def set_setting(c, key, value):
    c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, str(value)))
    c.commit()


def is_setup(c):
    return get_setting(c, "setup_complete") == "1" or bool(c.execute("SELECT 1 FROM users LIMIT 1").fetchone())

import json
import sqlite3
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE projects(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL);
CREATE TABLE accounts(
  id INTEGER PRIMARY KEY,
  project_id INTEGER NOT NULL REFERENCES projects(id),
  network TEXT NOT NULL CHECK(network IN ('tiktok','instagram','youtube')),
  handle TEXT NOT NULL, language TEXT NOT NULL,
  formats TEXT NOT NULL DEFAULT '[]', slots TEXT NOT NULL DEFAULT '[]',
  external_id TEXT, created_at TEXT NOT NULL,
  UNIQUE(network, handle));
CREATE TABLE media(
  id INTEGER PRIMARY KEY,
  project_id INTEGER REFERENCES projects(id),
  kind TEXT NOT NULL CHECK(kind IN ('video','slideshow')),
  format TEXT NOT NULL, language TEXT NOT NULL, title TEXT NOT NULL,
  files TEXT NOT NULL, duration REAL, width INTEGER, height INTEGER, thumb TEXT,
  no_music INTEGER NOT NULL DEFAULT 0, no_music_at TEXT, fingerprint TEXT,
  created_at TEXT NOT NULL);
CREATE TABLE posts(
  id INTEGER PRIMARY KEY,
  project_id INTEGER REFERENCES projects(id),
  media_id INTEGER REFERENCES media(id),
  title TEXT NOT NULL DEFAULT '', caption TEXT NOT NULL DEFAULT '', script TEXT NOT NULL DEFAULT '',
  format TEXT NOT NULL, language TEXT NOT NULL, ai_content INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE targets(
  id INTEGER PRIMARY KEY,
  post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  caption TEXT,
  status TEXT NOT NULL DEFAULT 'draft'
    CHECK(status IN ('draft','ready','scheduled','sending','uncertain','published')),
  scheduled_at TEXT, needs_reschedule INTEGER NOT NULL DEFAULT 0,
  confirmed_at TEXT, url TEXT, external_id TEXT, send_error TEXT,
  UNIQUE(post_id, account_id));
CREATE INDEX targets_when ON targets(scheduled_at);
CREATE TABLE remote_posts(
  id INTEGER PRIMARY KEY,
  account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  external_id TEXT NOT NULL, title TEXT NOT NULL DEFAULT '', url TEXT,
  published_at TEXT, format TEXT, UNIQUE(account_id, external_id));
CREATE TABLE account_snapshots(
  id INTEGER PRIMARY KEY,
  account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  taken_at TEXT NOT NULL, source TEXT NOT NULL,
  followers INTEGER, views INTEGER, likes INTEGER, posts INTEGER);
CREATE INDEX asnap ON account_snapshots(account_id, taken_at);
CREATE TABLE post_snapshots(
  id INTEGER PRIMARY KEY,
  remote_post_id INTEGER NOT NULL REFERENCES remote_posts(id) ON DELETE CASCADE,
  taken_at TEXT NOT NULL, source TEXT NOT NULL,
  views INTEGER, likes INTEGER, comments INTEGER, shares INTEGER);
CREATE INDEX psnap ON post_snapshots(remote_post_id, taken_at);
CREATE TABLE source_state(
  account_id INTEGER PRIMARY KEY REFERENCES accounts(id) ON DELETE CASCADE,
  last_try TEXT, last_ok TEXT, error TEXT, action TEXT);
CREATE TABLE send_attempts(
  id INTEGER PRIMARY KEY,
  target_id INTEGER NOT NULL REFERENCES targets(id) ON DELETE CASCADE,
  state TEXT NOT NULL CHECK(state IN ('started','done','uncertain','failed','cleared')),
  started_at TEXT NOT NULL, finished_at TEXT, remote_id TEXT, error TEXT);
-- Verrou anti-doublon : un seul envoi non résolu ou réussi par publication.
CREATE UNIQUE INDEX one_send ON send_attempts(target_id) WHERE state IN ('started','done','uncertain');
"""

DEFAULTS = {"timezone": "Europe/Paris", "posting_enabled": False, "tiktok_tested": False,
            "tiktok_blocked_until": None}


def path(mode: str):
    if mode not in config.MODES:
        raise ValueError("mode inconnu")
    return config.DATA / f"{mode}.db"


def media_dir(mode: str):
    d = config.DATA / f"media-{mode}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def connect(mode: str) -> sqlite3.Connection:
    config.DATA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path(mode), timeout=15, isolation_level=None, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    if db.execute("PRAGMA user_version").fetchone()[0] == 0:
        db.executescript("BEGIN IMMEDIATE;" + SCHEMA + "PRAGMA user_version=1; COMMIT;")
    return db


@contextmanager
def tx(db):
    if db.in_transaction:
        yield db
        return
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise


def get_setting(db, key):
    r = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return json.loads(r[0]) if r else DEFAULTS.get(key)


def set_setting(db, key, value):
    db.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               (key, json.dumps(value)))


def rows(db, sql, args=()):
    return [dict(r) for r in db.execute(sql, args)]


def one(db, sql, args=()):
    r = db.execute(sql, args).fetchone()
    return dict(r) if r else None

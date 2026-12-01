"""Tiny persistent cache for paid or remote API calls (LLM extraction, embeddings, n-gram lookups).

Every result is stored in a SQLite file under data/cache/, keyed on (kind, key). Re-running a day
therefore costs nothing and returns exactly the same descriptors, which keeps scores reproducible
even though current models don't accept temperature=0.

To force a fresh call for something, delete its row, or delete the whole file to start over.
"""
import hashlib
import json
import sqlite3
import threading

import config

_lock = threading.Lock()
_conn = None


def _db():
    global _conn
    if _conn is None:
        config.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(config.CACHE_PATH, check_same_thread=False)
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS cache ("
            " kind TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,"
            " created_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (kind, key))"
        )
    return _conn


def make_key(*parts):
    """Stable key from any JSON-serialisable parts (model name, prompt, input text...)."""
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


def get(kind, key):
    with _lock:
        row = _db().execute("SELECT value FROM cache WHERE kind=? AND key=?", (kind, key)).fetchone()
    return json.loads(row[0]) if row else None


def put(kind, key, value):
    with _lock:
        _db().execute(
            "INSERT OR REPLACE INTO cache (kind, key, value) VALUES (?, ?, ?)",
            (kind, key, json.dumps(value)),
        )
        _db().commit()


def cached(kind, key, compute):
    """Return the cached value for (kind, key), computing and storing it on a miss."""
    hit = get(kind, key)
    if hit is not None:
        return hit
    value = compute()
    put(kind, key, value)
    return value

"""Bounded local text cache. No source paths or images are stored."""

import os
import sqlite3
import sys
import time
import zlib
from pathlib import Path

LIMIT = 100_000_000
WEEK = 7 * 86400


def cache_dir():
    custom = os.getenv("FAST_READER_CACHE_DIR")
    if custom:
        path = Path(custom).expanduser()
        if not path.is_absolute():
            raise OSError("FAST_READER_CACHE_DIR must be absolute")
        return path
    home = Path.home()
    if sys.platform == "win32":
        return (
            Path(os.getenv("LOCALAPPDATA") or home / "AppData" / "Local")
            / "FastReader"
            / "0.1"
        )
    if sys.platform == "darwin":
        return home / "Library" / "Caches" / "FastReader" / "0.1"
    base = Path(os.getenv("XDG_CACHE_HOME") or "")
    return (base if base.is_absolute() else home / ".cache") / "fast-reader" / "0.1"


class Cache:
    def __init__(self, enabled, folder=None, limit=LIMIT):
        self.db = None
        self.limit = limit
        self.hits = 0
        self.warning = None
        if not enabled:
            return
        try:
            folder = folder or cache_dir()
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            db = sqlite3.connect(
                folder / "text-v1.sqlite", timeout=2, isolation_level=None
            )
            db.execute("PRAGMA secure_delete=ON")
            db.execute("PRAGMA journal_mode=DELETE")
            size = db.execute("PRAGMA page_size").fetchone()[0]
            db.execute(f"PRAGMA max_page_count={limit // size}")
            db.execute(
                "CREATE TABLE IF NOT EXISTS items (k TEXT PRIMARY KEY, t REAL, data BLOB)"
            )
            db.execute("DELETE FROM items WHERE t < ?", (time.time() - WEEK,))
            self.db = db
        except (OSError, sqlite3.Error) as e:
            self.warning = str(e)

    def get(self, key):
        if self.db is None:
            return
        try:
            row = self.db.execute("SELECT data FROM items WHERE k=?", (key,)).fetchone()
            if row:
                value = zlib.decompress(row[0]).decode()
                self.db.execute("UPDATE items SET t=? WHERE k=?", (time.time(), key))
                self.hits += 1
                return value
        except (sqlite3.Error, zlib.error, UnicodeError) as e:
            self.warning = str(e)

    def put(self, key, text):
        if self.db is None or not text.strip():
            return
        data = zlib.compress(text.encode(), 3)
        if len(data) > self.limit // 8:
            return
        try:
            while True:
                try:
                    self.db.execute(
                        "INSERT OR REPLACE INTO items VALUES(?,?,?)",
                        (key, time.time(), data),
                    )
                    break
                except sqlite3.OperationalError as e:
                    if getattr(e, "sqlite_errorcode", 0) != sqlite3.SQLITE_FULL:
                        raise
                    if not self.db.execute(
                        "DELETE FROM items WHERE k IN (SELECT k FROM items ORDER BY t LIMIT 5)"
                    ).rowcount:
                        raise
        except sqlite3.Error as e:
            self.warning = str(e)

    def clear(self):
        if self.db is None:
            raise RuntimeError(self.warning)
        self.db.execute("DELETE FROM items")
        self.db.execute("VACUUM")

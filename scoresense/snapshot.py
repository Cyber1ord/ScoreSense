"""Finished predictions saved in the database, so a new launch shows them straight away and only Refresh rebuilds them."""
import pickle
import sqlite3
from datetime import datetime

from scoresense import version

SCHEMA = "CREATE TABLE IF NOT EXISTS snapshots (name TEXT PRIMARY KEY, built_at TEXT, app_ver TEXT, day TEXT, data BLOB)"


def save(conn, name, day, data):
    try:
        conn.execute(SCHEMA)
        conn.execute("INSERT OR REPLACE INTO snapshots (name, built_at, app_ver, day, data) VALUES (?,?,?,?,?)",
                     (name, datetime.now().isoformat(timespec="seconds"), version.VERSION + version.build_number(), day,
                      sqlite3.Binary(pickle.dumps(data, protocol=4))))
        conn.commit()
    except Exception:
        pass            # not saving only means the next launch rebuilds


def load(conn, name):
    """(day, data), or None when nothing is saved, it came from another app version, or it cannot be read."""
    try:
        conn.execute(SCHEMA)
        r = conn.execute("SELECT app_ver, day, data FROM snapshots WHERE name=?", (name,)).fetchone()
        if not r or r[0] != version.VERSION + version.build_number():
            return None
        return r[1], pickle.loads(bytes(r[2]))
    except Exception:
        return None


def drop(conn, name):
    try:
        conn.execute(SCHEMA)
        conn.execute("DELETE FROM snapshots WHERE name=?", (name,))
        conn.commit()
    except Exception:
        pass

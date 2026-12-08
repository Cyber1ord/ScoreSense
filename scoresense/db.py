"""Database helpers. All app data lives in one SQLite file."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS matches (
    date TEXT, league TEXT, season TEXT, home TEXT, away TEXT,
    hg INTEGER, ag INTEGER,
    odds_h REAL, odds_d REAL, odds_a REAL, odds_src TEXT,
    UNIQUE(date, home, away)
);
CREATE TABLE IF NOT EXISTS fixtures (
    date TEXT, time TEXT, league TEXT, home TEXT, away TEXT,
    odds_h REAL, odds_d REAL, odds_a REAL,
    UNIQUE(date, home, away)
);
CREATE TABLE IF NOT EXISTS aliases (
    alias TEXT PRIMARY KEY, canonical TEXT
);
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY, name TEXT UNIQUE, kind TEXT, url TEXT,
    enabled INTEGER DEFAULT 1, builtin INTEGER DEFAULT 0, last_status TEXT, last_run TEXT
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS api_pred (
    fixture_id INTEGER PRIMARY KEY, date TEXT, home TEXT, away TEXT,
    p_h REAL, p_d REAL, p_a REAL, advice TEXT, over25 INTEGER
);
CREATE TABLE IF NOT EXISTS api_fixtures (fixture_id INTEGER PRIMARY KEY, date TEXT, time TEXT, home TEXT, away TEXT);
CREATE TABLE IF NOT EXISTS predictions (
    made_at TEXT, fixture_date TEXT, league TEXT, home TEXT, away TEXT,
    p_h REAL, p_d REAL, p_a REAL, model_version TEXT
);
"""


def connect(path: str = "scoresense.db") -> sqlite3.Connection:
    """Open the database. Rows can be read like dicts: row["home"]."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    """Create the tables if they are missing. Safe to call many times."""
    conn.executescript(SCHEMA)
    from scoresense.sources import seed_builtin
    seed_builtin(conn)
    conn.commit()

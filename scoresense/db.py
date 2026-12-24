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
CREATE TABLE IF NOT EXISTS fixture_odds_src (
    date TEXT, home TEXT, away TEXT, src TEXT, UNIQUE(date, home, away)
);
CREATE TABLE IF NOT EXISTS aliases (
    alias TEXT PRIMARY KEY, canonical TEXT
);
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY, name TEXT UNIQUE, kind TEXT, url TEXT,
    enabled INTEGER DEFAULT 1, builtin INTEGER DEFAULT 0, last_status TEXT, last_run TEXT
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS slip_picks (
    date TEXT, time TEXT, league TEXT, home TEXT, away TEXT, pick TEXT, odds REAL, chance REAL, source TEXT,
    UNIQUE(date, home, away)
);
CREATE TABLE IF NOT EXISTS my_basket (
    date TEXT, time TEXT, league TEXT, home TEXT, away TEXT, label TEXT, kind TEXT, chance REAL, src TEXT, added_at TEXT,
    UNIQUE(date, home, away)
);
CREATE TABLE IF NOT EXISTS tune_runs (
    run TEXT, param TEXT, value REAL, ll REAL, n INTEGER, better INTEGER, leagues INTEGER, base_ll REAL, is_base INTEGER
);
CREATE TABLE IF NOT EXISTS fav_games (
    date TEXT, home TEXT, away TEXT,
    UNIQUE(date, home, away)
);
CREATE TABLE IF NOT EXISTS fixture_ou (
    date TEXT, home TEXT, away TEXT, over_odds REAL, under_odds REAL,
    UNIQUE(date, home, away)
);
CREATE TABLE IF NOT EXISTS predictions (
    made_at TEXT, fixture_date TEXT, league TEXT, home TEXT, away TEXT,
    p_h REAL, p_d REAL, p_a REAL, model_version TEXT
);
-- Lookups made once per upcoming game (league history, each team's last game, the saved prediction): without these each one reads the whole table.
CREATE INDEX IF NOT EXISTS matches_league_date ON matches (league, date);
CREATE INDEX IF NOT EXISTS matches_home_date ON matches (home, date);
CREATE INDEX IF NOT EXISTS matches_away_date ON matches (away, date);
CREATE INDEX IF NOT EXISTS predictions_game ON predictions (fixture_date, home, away);
"""


def connect(path: str = "scoresense.db") -> sqlite3.Connection:
    """Open the database. Rows can be read like dicts: row["home"]."""
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    try:   # readers never wait for a writer: pages keep loading while Refresh saves data
        conn.execute("PRAGMA journal_mode=WAL")
    except sqlite3.DatabaseError:
        pass
    return conn


# Extra facts kept from each played match: shots, shots on target, and the OPENING odds
# (odds_h/d/a are the CLOSING odds, the fair benchmark for the model).
EXTRA_MATCH_COLUMNS = ["shots_h INTEGER", "shots_a INTEGER", "sot_h INTEGER", "sot_a INTEGER",
                       "op_h REAL", "op_d REAL", "op_a REAL", "op_src TEXT", "hthg INTEGER", "htag INTEGER",
                       "c_h INTEGER", "c_a INTEGER", "yc_h INTEGER", "yc_a INTEGER", "rc_h INTEGER", "rc_a INTEGER", "f_h INTEGER", "f_a INTEGER"]


def init_schema(conn: sqlite3.Connection) -> None:
    """Create the tables if they are missing. Safe to call many times."""
    conn.executescript(SCHEMA)
    have = {r[1] for r in conn.execute("PRAGMA table_info(matches)")}
    for col in EXTRA_MATCH_COLUMNS:
        if col.split()[0] not in have:
            conn.execute(f"ALTER TABLE matches ADD COLUMN {col}")
    from scoresense.track import SCHEMA as TRACK_SCHEMA
    conn.executescript(TRACK_SCHEMA)
    from scoresense.vitibet import SCHEMA as VITI_SCHEMA
    conn.executescript(VITI_SCHEMA)
    from scoresense.bloader import SCHEMA as BB_SCHEMA
    conn.executescript(BB_SCHEMA)
    from scoresense.bbline import SCHEMA as BBC_SCHEMA
    conn.executescript(BBC_SCHEMA)
    from scoresense.bball import SCHEMA as BBP_SCHEMA
    conn.executescript(BBP_SCHEMA)
    from scoresense.feedback import SCHEMA as FB_SCHEMA
    conn.executescript(FB_SCHEMA)
    from scoresense.lock import SCHEMA as LOCK_SCHEMA
    conn.executescript(LOCK_SCHEMA)
    from scoresense.fpl import SCHEMA as FPL_SCHEMA
    conn.executescript(FPL_SCHEMA)
    from scoresense.elo import CUP_SCHEMA
    conn.executescript(CUP_SCHEMA)
    from scoresense.oddsapi import BEST_SCHEMA
    conn.executescript(BEST_SCHEMA)
    from scoresense.oddsapi import BBL_SCHEMA
    conn.executescript(BBL_SCHEMA)
    from scoresense.oddsapi import BB_SCHEMA as BBO_SCHEMA
    conn.executescript(BBO_SCHEMA)
    from scoresense.vitibet import BASKET_SCHEMA
    conn.executescript(BASKET_SCHEMA)
    from scoresense.mypicks import SCHEMA as MP_SCHEMA, seed as mp_seed
    conn.executescript(MP_SCHEMA)
    from scoresense.mypicks import migrate as mp_migrate
    mp_migrate(conn)
    mp_seed(conn)
    from scoresense.track import backfill
    backfill(conn)
    # The first API-Football source (fixtures + predictions) is gone: clear what it left in an older database
    conn.execute("DROP TABLE IF EXISTS api_pred")
    conn.execute("DROP TABLE IF EXISTS api_fixtures")
    conn.execute("DELETE FROM sources WHERE kind='apifootball' AND name='API-Football'")      # the old source only; the new collector has its own name
    conn.execute("DELETE FROM fixtures WHERE league LIKE 'AF:%'")
    from scoresense.sources import seed_builtin
    seed_builtin(conn)
    conn.commit()
    from scoresense.oddshist import SCHEMA as OH_SCHEMA
    conn.executescript(OH_SCHEMA)
    from scoresense.ledger import SCHEMA as LG_SCHEMA
    conn.executescript(LG_SCHEMA)
    from scoresense.propline import repair
    repair(conn)
    conn.commit()
    from scoresense import shipped
    conn.executescript(shipped.SCHEMA)
    shipped.load(conn)

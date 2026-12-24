"""History that travels inside the app: past games and their prices. ESPN shows a game's price only until it starts, so a phone that was not looking at the time can never
save it, while the models learn most from exactly those prices. tools/ship_history.py makes the two files. Each is added to the phone's own data once, and never over it."""
import gzip
import json
import pkgutil
import zlib
from datetime import date, datetime

BASKETBALL = "bbseed.json.gz"      # {"games": [[league, date, home, away, points, points, neutral, spread, total, odds, odds]], "start": {league: the end of last season}}
# {"leagues": {ESPN's name: {"clubs": [...], "games": [[minute of the kick-off since 1970, season, home, away, goals, goals, odds, odds, odds]]}}, "names": {ESPN's spelling of a club: ours}}
FOOTBALL = "fbseed.json.gz"
SCHEMA = "CREATE TABLE IF NOT EXISTS espn_names (theirs TEXT PRIMARY KEY, ours TEXT);"
FILES = (BASKETBALL, FOOTBALL)
_kept = {}


def raw(name):
    try:
        return pkgutil.get_data("scoresense", name) or b""
    except Exception:
        return b""


def read(name):
    """The file's content, or {} when the app came without it."""
    data = raw(name)
    tag = zlib.crc32(data)
    if _kept.get(name, (None,))[0] != tag:
        _kept[name] = (tag, json.loads(gzip.decompress(data)) if data else {})
    return _kept[name][1]


def _mark(conn, name):
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", ("shipped_" + name.split(".")[0], f"{zlib.crc32(raw(name)):08x}"))


def had(conn):
    """Counts every file as already added: for a database that must hold only what somebody saved."""
    for name in FILES:
        if raw(name):
            _mark(conn, name)


def load(conn):
    """Adds each file the first time this phone meets it. Returns how many games got something from it."""
    n = 0
    for name, add in ((BASKETBALL, _basketball), (FOOTBALL, _football)):
        data = raw(name)
        row = conn.execute("SELECT value FROM settings WHERE key=?", ("shipped_" + name.split(".")[0],)).fetchone()
        if data and not (row and row[0] == f"{zlib.crc32(data):08x}"):
            n += add(conn, read(name))
            _mark(conn, name)
            if name == FOOTBALL:
                _kept.pop(name, None)            # needed this once only; the end of last season stays at hand for basketball
    conn.commit()
    return n


def _basketball(conn, d):
    n = 0
    for fam, day, h, a, hp, ap, neutral, *line in d["games"]:
        conn.execute("INSERT OR IGNORE INTO bb_games (date, league, home, away, hp, ap) VALUES (?,?,?,?,?,?)", (day, fam, h, a, hp, ap))
        n += conn.execute("INSERT OR IGNORE INTO bb_close (date, league, home, away, neutral, spread, total, odds_h, odds_a, seen) VALUES (?,?,?,?,?,?,?,?,?,'app')",
                          (day, fam, h, a, neutral, *line)).rowcount
    return n


def _football(conn, d):
    """A result the phone has keeps its own price if it has one; without one it gets the shipped price and season."""
    n = 0
    conn.executemany("INSERT OR REPLACE INTO espn_names (theirs, ours) VALUES (?,?)", d.get("names", {}).items())
    for slug, x in d["leagues"].items():
        have = {}
        for i, day, h, a in conn.execute("SELECT rowid, date, home, away FROM matches WHERE league=?", ("EX:" + slug,)):
            have.setdefault((h, a), []).append((date.fromisoformat(day), i))
        for minute, season, h, a, hg, ag, *odds in x["games"]:
            home, away, day = x["clubs"][h], x["clubs"][a], datetime.fromtimestamp(minute * 60).date()      # the phone's own clock, as for the games it reads itself
            src = "saved:espn" if odds[0] else None
            mine = next((i for when, i in have.get((home, away), ()) if abs((when - day).days) <= 1), None)
            if mine is None:
                n += conn.execute("INSERT OR IGNORE INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                                  (day.isoformat(), "EX:" + slug, str(season), home, away, hg, ag, *odds, src)).rowcount
            else:
                conn.execute("UPDATE matches SET season=? WHERE rowid=? AND COALESCE(season, '')=''", (str(season), mine))
                n += conn.execute("UPDATE matches SET odds_h=?, odds_d=?, odds_a=?, odds_src=? WHERE rowid=? AND odds_h IS NULL", (*odds, src, mine)).rowcount if src else 0
    return n

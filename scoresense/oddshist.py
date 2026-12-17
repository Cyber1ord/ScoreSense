"""Odds history: every price the app has seen, kept as it was when seen. Rows are only added, never changed, so a later
backtest can use the price that was really on offer at a given time (opening, at prediction time, closing).
A row is added only when the price differs from the last one stored for the same game, market, selection and line."""
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS odds_snapshots (
    sport TEXT, provider TEXT, date TEXT, home TEXT, away TEXT, market TEXT, selection TEXT, line REAL,
    odds REAL, observed_at TEXT
);
CREATE INDEX IF NOT EXISTS odds_snapshots_game ON odds_snapshots (sport, date, home, away, market, selection, observed_at);
"""


def _add(conn, sport, provider, day, home, away, market, selection, line, odds, now):
    if odds is None or odds <= 1:
        return 0
    last = conn.execute("SELECT odds FROM odds_snapshots WHERE sport=? AND date=? AND home=? AND away=? AND market=? AND selection=? "
                        "AND IFNULL(line,-999)=IFNULL(?,-999) ORDER BY rowid DESC LIMIT 1", (sport, day, home, away, market, selection, line)).fetchone()
    if last and abs(last[0] - odds) < 1e-9:
        return 0
    conn.execute("INSERT INTO odds_snapshots VALUES (?,?,?,?,?,?,?,?,?,?)", (sport, provider, day, home, away, market, selection, line, float(odds), now))
    return 1


def _dev(h, d, a):
    t = 1 / h + 1 / d + 1 / a
    return (1 / h) / t, (1 / a) / t


def log_moves(conn, today, now=None):
    """For each upcoming football game with at least two different saved prices: how far the (margin-removed) price has moved since the first one,
    as away minus home chance, written to sig_log as `move_diff`. Only games that have not kicked off, so the value is what was knowable beforehand.
    Returns the number of games logged. The market line is untouched: this is a candidate signal that only helps if its own test proves it."""
    from scoresense import kickoff, residual
    residual.ensure(conn)
    clock = kickoff.aware(__import__("datetime").datetime.fromisoformat(now)) if now else None
    n = 0
    for g in conn.execute("SELECT DISTINCT date, home, away FROM odds_snapshots WHERE sport='football' AND market='1x2' AND date>=?", (today,)).fetchall():
        first, last = {}, {}
        for r in conn.execute("SELECT selection, odds FROM odds_snapshots WHERE sport='football' AND market='1x2' AND date=? AND home=? AND away=? "
                              "ORDER BY rowid", (g[0], g[1], g[2])):
            first.setdefault(r[0], r[1])
            last[r[0]] = r[1]
        if len(first) < 3 or first == last or kickoff.started(conn, g[0], g[1], g[2], clock):
            continue
        h0, a0 = _dev(first["home"], first["draw"], first["away"])
        h1, a1 = _dev(last["home"], last["draw"], last["away"])
        residual.log_signal(conn, g[0], g[1], g[2], "move_diff", (a1 - a0) - (h1 - h0))
        n += 1
    return n


def record_all(conn, football=True, basketball=True, now=None):
    """Store the prices now in the database for upcoming games. Returns how many new rows were added."""
    conn.executescript(SCHEMA)
    now = now or datetime.now().isoformat(timespec="seconds")
    n = 0
    today = now[:10]
    if football:
        src = {(r[0], r[1], r[2]): r[3] for r in conn.execute("SELECT date, home, away, src FROM fixture_odds_src")}
        for r in conn.execute("SELECT date, home, away, odds_h, odds_d, odds_a FROM fixtures WHERE date>=?", (today,)).fetchall():
            prov = src.get((r[0], r[1], r[2]), "app main line")
            for sel, o in (("home", r[3]), ("draw", r[4]), ("away", r[5])):
                n += _add(conn, "football", prov, r[0], r[1], r[2], "1x2", sel, None, o, now)
        for r in conn.execute("SELECT date, home, away, over_odds, under_odds FROM fixture_ou WHERE date>=?", (today,)).fetchall():
            n += _add(conn, "football", "app main line", r[0], r[1], r[2], "total_goals", "over", 2.5, r[3], now)
            n += _add(conn, "football", "app main line", r[0], r[1], r[2], "total_goals", "under", 2.5, r[4], now)
    if basketball:
        try:
            for r in conn.execute("SELECT date, home, away, odds_h, odds_a FROM bb_odds WHERE date>=?", (today,)).fetchall():
                n += _add(conn, "basketball", "oddsapi", r[0], r[1], r[2], "winner", "home", None, r[3], now)
                n += _add(conn, "basketball", "oddsapi", r[0], r[1], r[2], "winner", "away", None, r[4], now)
            for r in conn.execute("SELECT date, home, away, kind, line, price_a, price_b FROM bb_lines WHERE date>=?", (today,)).fetchall():
                a, b = ("over", "under") if r[3] == "total" else ("home", "away")
                mk = "total_points" if r[3] == "total" else "handicap"
                n += _add(conn, "basketball", "oddsapi", r[0], r[1], r[2], mk, a, r[4], r[5], now)
                n += _add(conn, "basketball", "oddsapi", r[0], r[1], r[2], mk, b, r[4], r[6], now)
        except Exception:
            pass          # the basketball tables do not exist until the first basketball refresh
    if football:
        try:
            log_moves(conn, today, now)
        except Exception:
            pass          # a signal that cannot be computed must never stop the prices from being saved
    conn.commit()
    return n

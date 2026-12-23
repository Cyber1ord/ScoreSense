"""College and NBA basketball: how strong every team is, in points, read mostly from the closing lines of its EARLIER games.

A closing line is the bookmakers' own verdict on both teams once all the money is in. It is far less noisy than one final score, so it teaches a team's strength
much faster. The line of the game being predicted is never used: only games of earlier days. Each season starts from where the last one ended.

Settings were chosen on the 2025-26 season only and then tested on games of 2026-27 that had no part in it (each day predicted from two days before and earlier):
  college, 1,865 games: margin missed by 9.5 points (scores-only model 10.2, the closing line itself 9.4), winner right 74.8% (72.6%, 74.3%), log-loss .466 (.500, .461)
  NBA, 350 games: 10.6 points (11.0, 10.5), log-loss .624 (.637, .614). EuroLeague, EuroCup and WNBA have no free past lines, so they stay with the scores-only model in bball.py."""
from math import erf, sqrt

import numpy as np
import pandas as pd

from scoresense import shipped

SCHEMA = """
CREATE TABLE IF NOT EXISTS bb_close (
    date TEXT, league TEXT, home TEXT, away TEXT, neutral INTEGER, spread REAL, total REAL, odds_h REAL, odds_a REAL, seen TEXT,
    UNIQUE(date, home, away)
);
"""
# pull: how strongly a team is held to its starting strength; score: what one real score counts beside one closing line; half: days until a game counts half;
# sd: how far real results land from the prediction, in points; carry: the share of last season's strength a team starts with
FAMILIES = {
    "NCAA": dict(margin=dict(pull=.1, score=.1, half=400.0), total=dict(pull=.25, score=.3, half=60.0), sd=11.5, sd_total=17.0, carry=.8, carry_total=.5, tired=False),
    "NBA": dict(margin=dict(pull=1.0, score=.1, half=10.0), total=dict(pull=.25, score=.3, half=15.0), sd=11.5, sd_total=18.5, carry=.7, carry_total=.5, tired=True)}
CAP = 30.0               # a bigger win than this says little more about strength
EDGE, TIRED = 3.0, -2.1  # where the home edge and the price of playing two days in a row start; both are learned from the lines
MIN_LINES = 40           # fewer than this and no last season to start from: the scores-only model does the job
SEASON_LINES = 300       # a stored season this full can start the next one
END_HALF = 60.0          # how strong a team was at the end of a season is read from a longer stretch than how strong it is this week


def season(day):
    """The year a season began: Aug 2026 to Jul 2027 is 2026."""
    day = pd.Timestamp(day)
    return day.year if day.month >= 8 else day.year - 1


def _ridge(h, a, s, X, y, w, k, pull, start, xp, xs):
    """Least squares for y = r[h] + s*r[a] + X@b, every r pulled towards its start and every b towards xs. Returns (r, b)."""
    n = X.shape[1]
    A, v = np.zeros((k + n, k + n)), np.zeros(k + n)

    def block(i, j, q):
        return np.bincount(i * k + j, q, k * k).reshape(k, k)
    if len(y):
        A[:k, :k] = block(h, h, w) + block(a, a, w) + s * (block(h, a, w) + block(a, h, w))
        v[:k] = np.bincount(h, w * y, k) + s * np.bincount(a, w * y, k)
        for c in range(n):
            q = w * X[:, c]
            A[:k, k + c] = A[k + c, :k] = np.bincount(h, q, k) + s * np.bincount(a, q, k)
            A[k + c, k:] = q @ X
            v[k + c] = q @ y
    d = np.r_[np.full(k, pull), xp]
    A[np.arange(k + n), np.arange(k + n)] += d
    v += d * np.r_[start, xs]
    b = np.linalg.solve(A, v)
    return b[:k], b[k:]


class LineModel:
    """Same answers as bball.BasketModel, learned from lines."""
    p_scale = 1.0

    def __init__(self, fam):
        self.fam, self.q = fam, FAMILIES[fam]

    def fit(self, games, as_of, start=None, half=None):
        """games: finished games of this season with date, home, away, hp, ap, neutral, spread (the home team's line), total, rest_h, rest_a. spread and total may be empty.
        Only days before `as_of` are read. start: the end of last season, {"m": {team: points}, "t": {...}, "edge", "base", "low"}."""
        q, st = self.q, start or {}
        g = games[games["date"] < pd.Timestamp(as_of)]
        self.teams = sorted(set(g["home"]) | set(g["away"]) | set(st.get("m", {})))
        self.index = {t: i for i, t in enumerate(self.teams)}
        self.low = float(st.get("low", 0.0))
        k = len(self.teams)
        h, a = (g[x].map(self.index).to_numpy(int) for x in ("home", "away"))
        age = (pd.Timestamp(as_of) - g["date"]).dt.days.to_numpy(float)
        sign = 1.0 - g["neutral"].fillna(0).to_numpy(float)
        tired = ((g["rest_h"].fillna(9) <= 1).to_numpy(float) - (g["rest_a"].fillna(9) <= 1).to_numpy(float)) * q["tired"]
        first = {n: np.array([d.get(t, low) for t in self.teams], float) for n, d, low in (
            ("m", {t: v * q["carry"] for t, v in st.get("m", {}).items()}, self.low), ("t", {t: v * q["carry_total"] for t, v in st.get("t", {}).items()}, 0.0))}

        def both(line, real, p):
            """The line and the real result of the same games, one under the other, each with its weight."""
            ok, w = ~np.isnan(line), .5 ** (age / (half or p["half"]))
            pick = np.r_[np.where(ok)[0], np.arange(len(g))]
            return pick, np.r_[line[ok], real], np.r_[w[ok], w * p["score"]]
        p = q["margin"]
        i, y, w = both(-g["spread"].to_numpy(float), np.clip((g["hp"] - g["ap"]).to_numpy(float), -CAP, CAP), p)
        self.r, b = _ridge(h[i], a[i], -1.0, np.c_[sign, tired][i], y, w, k, p["pull"], first["m"], np.array([40.0, 40.0]), np.array([st.get("edge", EDGE), TIRED * q["tired"]]))
        self.edge, self.tired = float(b[0]), float(b[1])
        p = q["total"]
        i, y, w = both(g["total"].to_numpy(float), (g["hp"] + g["ap"]).to_numpy(float), p)
        base = st.get("base") or (float(np.mean(y)) if len(y) else 145.0 if self.fam == "NCAA" else 228.0)
        self.s, b = _ridge(h[i], a[i], 1.0, np.ones((len(i), 1)), y, w, k, p["pull"], first["t"], np.array([5.0]), np.array([base]))
        self.base = float(b[0])
        return self

    def predict(self, home, away, rest_h=None, rest_a=None, neutral=False):
        ih, ia = self.index.get(home), self.index.get(away)
        tired = float(rest_h is not None and rest_h <= 1) - float(rest_a is not None and rest_a <= 1)
        rh, ra = (self.low if i is None else self.r[i] for i in (ih, ia))
        margin = float((0.0 if neutral else self.edge) + self.tired * tired + rh - ra)
        total = float(self.base + sum(0.0 if i is None else self.s[i] for i in (ih, ia)))
        p = 0.5 * (1 + erf(margin / self.q["sd"] / sqrt(2)))
        return {"p_scale": 1.0, "pts_h": (total + margin) / 2, "pts_a": (total - margin) / 2, "margin": margin, "total": total, "p_home": p, "p_away": 1 - p,
                "sd_margin": self.q["sd"], "sd_total": self.q["sd_total"], "unseen": [t for t, i in ((home, ih), (away, ia)) if i is None]}

    def ending(self):
        """What the next season starts from."""
        return {"m": dict(zip(self.teams, map(float, self.r))), "t": dict(zip(self.teams, map(float, self.s))), "edge": self.edge, "base": self.base,
                "low": float(np.quantile(self.r, .1)) if len(self.r) else 0.0}


# ------------------------------------------------------------------ the store
def table(conn, fam):
    """Every finished game of a competition with its line, when one was saved, and both teams' days of rest."""
    from scoresense.bball import add_rest
    g = pd.read_sql_query("SELECT g.date, g.home, g.away, g.hp, g.ap, c.neutral, c.spread, c.total, c.odds_h, c.odds_a FROM bb_games g LEFT JOIN bb_close c "
                          "ON c.date=g.date AND c.home=g.home AND c.away=g.away WHERE g.league=? AND g.hp IS NOT NULL", conn, params=(fam,), parse_dates=["date"])
    for x in ("neutral", "spread", "total", "odds_h", "odds_a"):
        g[x] = pd.to_numeric(g[x], errors="coerce")
    return add_rest(g) if len(g) else g.assign(rest_h=None, rest_a=None)


def _start(g, fam, year):
    """Where season `year` starts from: the stored lines of the season before, or the end of last season that ships with the app."""
    past = g[g["date"].map(season) == year - 1] if len(g) else g
    if len(past) and past["spread"].notna().sum() >= SEASON_LINES:
        return LineModel(fam).fit(past, past["date"].max() + pd.Timedelta(days=1), half=END_HALF).ending()
    end = (shipped.read(FILE).get("start") or {}).get(fam)
    return end if end and end.get("season") == year - 1 else None


def at(g, fam, as_of, starts=None):
    """The model as it stood on a day, from table(); None when there are too few lines to learn from."""
    year = season(as_of)
    starts = {} if starts is None else starts
    if year not in starts:
        starts[year] = _start(g, fam, year)
    now = g[g["date"].map(season) == year] if len(g) else g
    if starts[year] is None and now.loc[now["date"] < pd.Timestamp(as_of), "spread"].notna().sum() < MIN_LINES:
        return None
    return LineModel(fam).fit(now, as_of, starts[year])


def build(conn, fam, today):
    """Today's model for a competition, or None (then the scores-only model is used)."""
    return at(table(conn, fam), fam, today) if fam in FAMILIES else None


def neutral(conn, day, home, away):
    """Was, or will, this game be on a neutral court? Sites may date a late game a day later and call the other team the home side."""
    r = conn.execute("SELECT MAX(neutral) FROM bb_close WHERE date BETWEEN date(?,'-1 day') AND ? AND ((home=? AND away=?) OR (home=? AND away=?))", (day, day, home, away, away, home)).fetchone()
    return bool(r and r[0])


def market(conn):
    """{(date, home, away): the bookmakers' home-win chance} from the last line saved before each game: their winner price without its margin, else the points line."""
    out = {}
    for d, h, a, s, oh, oa in conn.execute("SELECT date, home, away, spread, odds_h, odds_a FROM bb_close WHERE spread IS NOT NULL OR odds_h IS NOT NULL"):
        out[(d, h, a)] = (1 / oh) / (1 / oh + 1 / oa) if oh and oa else 0.5 * (1 + erf(-s / 11.0 / sqrt(2))) if s is not None else None
    return {k: v for k, v in out.items() if v is not None}


def _dec(x):
    """American odds as decimal odds, or None."""
    try:
        v = float(str(x).replace("EVEN", "100"))
    except ValueError:
        return None
    return None if v == 0 else round(1 + v / 100 if v > 0 else 1 + 100 / -v, 4)


def keep(conn, data, fam, today):
    """Saves the lines on an ESPN scoreboard. A game to come gets its newest line; one that has begun keeps the last line from before. Returns how many lines were saved."""
    from scoresense.bloader import game_day, real_games
    n = 0
    for e, k in real_games(data):
        side = {x.get("homeAway"): x for x in k.get("competitors", [])}
        if not {"home", "away"} <= set(side):
            continue
        key = (game_day(e["date"]), side["home"]["team"]["displayName"], side["away"]["team"]["displayName"])
        neut = int(bool(k.get("neutralSite")))
        o = next((x for x in (k.get("odds") or []) if isinstance(x, dict) and x.get("spread") is not None), None)
        if (e.get("status") or k.get("status") or {}).get("type", {}).get("state") == "pre" and o:
            ml = o.get("moneyline") or {}
            oh, oa = (_dec((((ml.get(s) or {}).get("close") or {}).get("odds")) or (o.get(s + "TeamOdds") or {}).get("moneyLine")) for s in ("home", "away"))
            v = (neut, float(o["spread"]), o.get("overUnder"), oh, oa, today)
            if not conn.execute("UPDATE bb_close SET neutral=?, spread=?, total=?, odds_h=?, odds_a=?, seen=? WHERE date=? AND home=? AND away=?", v + key).rowcount:
                conn.execute("INSERT INTO bb_close (date, home, away, league, neutral, spread, total, odds_h, odds_a, seen) VALUES (?,?,?,?,?,?,?,?,?,?)", key + (fam,) + v)
            n += 1
        elif neut:
            conn.execute("INSERT OR IGNORE INTO bb_close (date, home, away, league, neutral) VALUES (?,?,?,?,1)", key + (fam,))
    conn.commit()
    return n


# ------------------------------------------------------------------ the history that ships with the app
FILE = "bbseed.json.gz"      # {"games": [[league, date, home, away, points, points, neutral, spread, total, odds, odds]], "start": {league: the end of last season}}


def load_shipped(conn):
    """Adds the shipped games and lines the phone does not have."""
    def add(d):
        n = 0
        for fam, day, h, a, hp, ap, neut, *line in d["games"]:
            conn.execute("INSERT OR IGNORE INTO bb_games (date, league, home, away, hp, ap) VALUES (?,?,?,?,?,?)", (day, fam, h, a, hp, ap))
            n += conn.execute("INSERT OR IGNORE INTO bb_close (date, league, home, away, neutral, spread, total, odds_h, odds_a, seen) VALUES (?,?,?,?,?,?,?,?,?,'app')",
                              (day, fam, h, a, neut, *line)).rowcount
        return n
    return shipped.once(conn, FILE, add)

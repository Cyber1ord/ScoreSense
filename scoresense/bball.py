"""Basketball model: every team gets an attack and a defence rating in points, there is a home edge and a back-to-back penalty.
Fitted by weighted ridge regression on both teams' points (recent games count more). Gives the predicted score, margin, total
and the chance of a home win. Tested on past games with a walk-forward backtest, like the football model.
Used where no past prices are free (EuroLeague, EuroCup, WNBA); college and the NBA learn from closing lines instead, see bbline.py."""
import re
import unicodedata
from math import erf, sqrt

import numpy as np
import pandas as pd
from scipy import sparse

TIRED_DAYS = 1   # played yesterday (rest of 1 day or less) counts as a back-to-back


def _phi(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def add_rest(g):
    """Days since each team's previous game, known from the schedule before tip-off. First game of the data: None."""
    g = g.sort_values("date").reset_index(drop=True)
    last, rh, ra = {}, [], []
    for r in g.itertuples():
        rh.append((r.date - last[r.home]).days if r.home in last else None)
        ra.append((r.date - last[r.away]).days if r.away in last else None)
        last[r.home] = last[r.away] = r.date
    return g.assign(rest_h=rh, rest_a=ra)


class BasketModel:
    def __init__(self, half_life_days=150.0, ridge=8.0, p_scale=1.0):
        self.half_life, self.ridge, self.p_scale = half_life_days, ridge, p_scale
        self.teams, self.index = [], {}

    def fit(self, games, as_of):
        g = add_rest(games[games["date"] < as_of])
        self.teams = sorted(set(g["home"]) | set(g["away"]))
        self.index = {t: i for i, t in enumerate(self.teams)}
        n, k = len(g), len(self.teams)
        if n == 0:
            self.mu, self.home_edge, self.rest_pen, self.sd_margin, self.sd_total = 110.0, 0.0, 0.0, 12.0, 20.0
            self.off, self.dfn = np.zeros(0), np.zeros(0)
            return self
        age = (pd.Timestamp(as_of) - g["date"]).dt.days.to_numpy(float)
        w = 0.5 ** (age / self.half_life)
        hi = g["home"].map(self.index).to_numpy()
        ai = g["away"].map(self.index).to_numpy()
        tired_h = (g["rest_h"].fillna(9) <= TIRED_DAYS).to_numpy(float)
        tired_a = (g["rest_a"].fillna(9) <= TIRED_DAYS).to_numpy(float)
        # columns: mu, home edge, tired, attack[k], defence[k]; two rows per game (home points, away points). Sparse: a big league
        # (hundreds of teams, thousands of games) would need a huge dense table, far too slow and heavy for a phone.
        y = np.concatenate([g["hp"].to_numpy(float), g["ap"].to_numpy(float)])
        r = np.arange(n)
        rows = np.concatenate([np.tile(np.arange(2 * n), 3), r, n + r, r, n + r])
        cols = np.concatenate([np.zeros(2 * n, int), np.ones(2 * n, int), np.full(2 * n, 2, int),
                               3 + hi, 3 + ai, 3 + k + ai, 3 + k + hi])
        vals = np.concatenate([np.ones(2 * n), np.concatenate([np.full(n, 0.5), np.full(n, -0.5)]), np.concatenate([tired_h, tired_a]),
                               np.ones(2 * n), -np.ones(2 * n)])
        X = sparse.csr_matrix((vals, (rows, cols)), shape=(2 * n, 3 + 2 * k))
        W = np.concatenate([w, w])
        pen = np.zeros(3 + 2 * k)
        pen[:3] = (1e-6, 1e-6, 5.0)   # a tiny anchor keeps the fit solvable; the back-to-back effect is shrunk towards 0
        pen[3:] = self.ridge
        Xt = X.T.tocsr()
        A = (Xt @ X.multiply(W[:, None]).tocsr()).toarray() + np.diag(pen)
        beta = np.linalg.solve(A, Xt @ (W * y))
        self.mu, self.home_edge, self.rest_pen = float(beta[0]), float(beta[1]), float(beta[2])
        self.off, self.dfn = beta[3:3 + k], beta[3 + k:]
        pred = X @ beta
        res_h, res_a = (y - pred)[:n], (y - pred)[n:]
        wt = w / w.sum()
        self.sd_margin = float(max(5.0, np.sqrt(np.sum(wt * (res_h - res_a) ** 2))))
        self.sd_total = float(max(8.0, np.sqrt(np.sum(wt * (res_h + res_a) ** 2))))
        return self

    def _rating(self, team):
        i = self.index.get(team)
        return (self.off[i], self.dfn[i]) if i is not None else (0.0, 0.0)

    def predict(self, home, away, rest_h=None, rest_a=None, neutral=False):
        oh, dh = self._rating(home)
        oa, da = self._rating(away)
        th = 1.0 if rest_h is not None and rest_h <= TIRED_DAYS else 0.0
        ta = 1.0 if rest_a is not None and rest_a <= TIRED_DAYS else 0.0
        edge = 0.0 if neutral else self.home_edge
        pts_h = self.mu + edge / 2 + oh - da + self.rest_pen * th
        pts_a = self.mu - edge / 2 + oa - dh + self.rest_pen * ta
        margin = pts_h - pts_a
        p = _phi(self.p_scale * margin / self.sd_margin)
        return {"p_scale": self.p_scale, "pts_h": pts_h, "pts_a": pts_a, "margin": margin, "total": pts_h + pts_a, "p_home": p, "p_away": 1 - p,
                "sd_margin": self.sd_margin, "sd_total": self.sd_total, "unseen": [t for t in (home, away) if t not in self.index]}



def backtest(games, start, step_days=14, min_games=60, **kw):
    """Walk forward: fit on everything before each window, predict that window's games, never peek ahead."""
    g = add_rest(games)
    start = pd.Timestamp(start)
    end = g["date"].max() + pd.Timedelta(days=1)
    ll, br, hit, mae, n = [], [], [], [], 0
    t = start
    while t < end:
        nxt = t + pd.Timedelta(days=step_days)
        test = g[(g["date"] >= t) & (g["date"] < nxt)]
        if len(test) and (g["date"] < t).sum() >= min_games:
            m = BasketModel(**kw).fit(g, as_of=t)
            for r in test.itertuples():
                p = m.predict(r.home, r.away, None if pd.isna(r.rest_h) else r.rest_h, None if pd.isna(r.rest_a) else r.rest_a)
                win = 1.0 if r.hp > r.ap else 0.0
                pw = min(max(p["p_home"], 1e-6), 1 - 1e-6)
                ll.append(-(win * np.log(pw) + (1 - win) * np.log(1 - pw)))
                br.append((pw - win) ** 2)
                hit.append((pw > 0.5) == bool(win))
                mae.append(abs(p["margin"] - (r.hp - r.ap)))
        t = nxt
    n = len(ll)
    return {"n": n, "logloss": float(np.mean(ll)) if n else None, "brier": float(np.mean(br)) if n else None,
            "acc": float(np.mean(hit)) if n else None, "margin_mae": float(np.mean(mae)) if n else None}


# ---------------- using the model on the games Vitibet lists ----------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS bb_pred (
    date TEXT, home TEXT, away TEXT, family TEXT, canon_h TEXT, canon_a TEXT,
    p_home REAL, pts_h REAL, pts_a REAL, made_at TEXT,
    UNIQUE(date, home, away)
);
"""
# (half-life in days, ridge) tuned per competition on past seasons, see "How it works"
FAMILY_PARAMS = {"NBA": (60.0, 2.0), "WNBA": (90.0, 0.3), "EuroLeague": (600.0, 8.0), "EuroCup": (600.0, 8.0),
                 "NCAA": (600.0, 0.2)}   # NCAA: tuned on 5,400 walk-forward games, 72% right, margin error 10.1
# Win-chance scale per competition: p = Phi(scale * margin / sd). Walk-forward on 12,738 games, fitted on the earlier half and scored on the later half:
# only NCAA is clearly overconfident (scale about 0.7; later-half log-loss -0.0075 +/-0.0061). NBA, WNBA, EuroLeague and EuroCup were within noise, so they stay at 1.
FAMILY_SCALE = {"NCAA": 0.73}
SITE_ALIASES = {"lyon villeurbanne": "LDLC ASVEL Villeurbanne", "olimpia milano": "Armani Olimpia Milan"}


def _tokens(name):
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return [t for t in re.split(r"[^a-z0-9]+", text) if t]


def find_team(name, teams):
    """Match a team name as another site spells it to the names we hold. None if there is no single clear match."""
    teams = set(teams)
    tok = _tokens(name)
    if not tok:
        return None
    for t in teams:
        if _tokens(t) == tok:
            return t
    alias = SITE_ALIASES.get(" ".join(tok))
    if alias in teams:
        return alias
    hit = [t for t in teams if set(tok) <= set(_tokens(t))]
    return hit[0] if len(hit) == 1 else None


def predict_upcoming(conn, today):
    """The model's line for every listed game that is still to be played: from past closing lines in college and the NBA (bbline), from past scores elsewhere.
    The first line made for a game is kept for grading."""
    from scoresense import bbline
    games = pd.read_sql_query("SELECT date, league, home, away, hp, ap FROM bb_games", conn, parse_dates=["date"])
    up = [tuple(r) for r in conn.execute("SELECT date, home, away FROM viti_bb WHERE final_h IS NULL AND date >= ?", (today,)).fetchall()]
    try:      # games that only the bookmaker odds list (Vitibet may be down) get a line too
        up += [tuple(r) for r in conn.execute("SELECT date, home, away FROM bb_odds WHERE date >= ?", (today,)).fetchall() if tuple(r) not in up]
    except Exception:
        pass
    if games.empty or not up:
        return {}
    fams = {}
    for fam, params in FAMILY_PARAMS.items():
        g = games[games["league"] == fam]
        m = bbline.build(conn, fam, today)
        if m:
            fams[fam] = (m, set(m.teams), g)
        elif len(g) >= 60:
            m = BasketModel(*params, p_scale=FAMILY_SCALE.get(fam, 1.0)).fit(g, as_of=pd.Timestamp(today))
            fams[fam] = (m, set(g["home"]) | set(g["away"]), g)
    out = {}
    for d, h, a in up:
        for fam, (m, teams, g) in fams.items():
            ch, ca = find_team(h, teams), find_team(a, teams)
            if not (ch and ca):
                continue
            day = pd.Timestamp(d)
            rest = []
            for t in (ch, ca):
                prev = g[((g["home"] == t) | (g["away"] == t)) & (g["date"] < day)]["date"]
                rest.append(None if prev.empty else (day - prev.max()).days)
            p = m.predict(ch, ca, rest[0], rest[1], bbline.neutral(conn, d, ch, ca))
            p.update(family=fam, canon_h=ch, canon_a=ca, rest_h=rest[0], rest_a=rest[1], p_home_base=p["p_home"], news=None)
            if not conn.execute("SELECT 1 FROM bb_pred WHERE date=? AND home=? AND away=?", (d, h, a)).fetchone():
                conn.execute("INSERT INTO bb_pred VALUES (?,?,?,?,?,?,?,?,?,?)",     # the pure model line is what is kept for grading
                             (d, h, a, fam, ch, ca, p["p_home"], p["pts_h"], p["pts_a"], str(today)))
            out[(d, h, a)] = p
            break
    conn.commit()
    return out


def _played(conn, day, home, away):
    """The stored game behind a listing. The odds and Vitibet date a game by local time and spell teams their own way; the score feed uses the US date
    and its own names, so a late game sits one day earlier there. (On his data the exact match found 56 of 218 finished games.) None unless exactly one fits."""
    names = [(home, away)]
    try:
        r = conn.execute("SELECT canon_h, canon_a FROM bb_pred WHERE date=? AND home=? AND away=?", (day, home, away)).fetchone()
        if r and (r[0], r[1]) not in names:
            names.append((r[0], r[1]))
        for h, a in names:
            got = conn.execute("SELECT date, home, away, hp, ap FROM bb_games WHERE home=? AND away=? AND hp IS NOT NULL AND date BETWEEN date(?,'-1 day') AND ?",
                               (h, a, day, day)).fetchall()
            if len(got) == 1:
                return got[0]
    except Exception:
        pass
    return None


def final_score(conn, day, home, away):
    """(home points, away points) of a finished game, or None."""
    g = _played(conn, day, home, away)
    return (g[3], g[4]) if g else None


def priced_games(conn):
    """{(date, home, away) as the score feed has them: (home odds, away odds)} for every finished game with a saved bookmaker price."""
    out = {}
    try:
        for d, h, a, oh, oa in conn.execute("SELECT date, home, away, odds_h, odds_a FROM bb_odds WHERE odds_h IS NOT NULL AND odds_a IS NOT NULL").fetchall():
            g = _played(conn, d, h, a)
            if g:
                out[(g[0], g[1], g[2])] = (oh, oa)
    except Exception:
        pass
    return out


def duel(conn):
    """Games that finished where both the model (line saved before the game) and Vitibet gave a view: who picked the winner more often."""
    n = model = viti = 0
    rows = conn.execute("SELECT v.*, p.p_home AS mp FROM viti_bb v JOIN bb_pred p ON p.date=v.date AND p.home=v.home AND p.away=v.away "
                        "WHERE v.final_h IS NOT NULL").fetchall()
    for r in rows:
        if r["final_h"] == r["final_a"]:
            continue
        home_won = r["final_h"] > r["final_a"]
        n += 1
        model += (r["mp"] > 0.5) == home_won
        viti += ((r["p1"] > r["p2"]) == home_won)
    return {"n": n, "model": int(model), "vitibet": int(viti)}

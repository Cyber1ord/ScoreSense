"""Our own club Elo rating, for games the main model has no history for (European cup nights).
Built from every stored league result plus the cup results, so clubs from different leagues are linked through the cup games."""
import math
import re
import unicodedata
from datetime import date

import numpy as np

from scoresense.oddsapi import ALIASES

START, K, HOME_ADV, NU = 1500.0, 20.0, 65.0, 0.5   # tuned on 801 cup games played after 1 Aug 2025 (log-loss 0.966 v 1.028 for base rates)
CUP_SCHEMA = """
CREATE TABLE IF NOT EXISTS cup_games (
    date TEXT, league TEXT, home TEXT, away TEXT, hg INTEGER, ag INTEGER,
    UNIQUE(date, home, away)
);
"""
ESPN_SOCCER = "https://site.api.espn.com/apis/site/v2/sports/soccer"
CUPS = {"UCL": "uefa.champions", "UEL": "uefa.europa", "UECL": "uefa.europa.conf"}
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 12) ScoreSense/1.0"}


CUP_ALIASES = {"Athletic Club": "Ath Bilbao", "Borussia Mönchengladbach": "M'gladbach", "FC Cologne": "FC Koln", "Internazionale": "Inter",
               "Stade Rennais": "Rennes", "Bayern München": "Bayern Munich", "Atlético Madrid": "Ath Madrid", "Paris Saint-Germain": "Paris SG"}


def _tokens(name):
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return [t for t in re.split(r"[^a-z0-9]+", text) if t and t not in ("fc", "cf", "afc", "sc", "ac", "as", "us", "ss", "fk", "sk", "club")]


class Names:
    """Maps a club as any feed spells it to one name."""
    def __init__(self, known):
        self.known = set(known)
        self.by_tok = {}
        for k in self.known:
            self.by_tok.setdefault(tuple(_tokens(k)), k)
        self.cache = {}

    def canon(self, name):
        if name in self.cache:
            return self.cache[name]
        out = name
        if name in self.known:
            out = name
        else:
            al = CUP_ALIASES.get(name) or ALIASES.get(name)
            if al in self.known:
                out = al
            else:
                tk = tuple(_tokens(name))
                if tk in self.by_tok:
                    out = self.by_tok[tk]
                else:
                    hits = [v for k, v in self.by_tok.items() if k and (set(k) <= set(tk) or set(tk) <= set(k)) and min(len(k), len(tk)) >= 1
                            and (len(k) > 1 or len(tk) > 1 or k == tk)]
                    if len(hits) == 1:
                        out = hits[0]
        self.cache[name] = out
        return out


def expected(diff):
    """Chance of the stronger-minus-weaker rating gap `diff` scoring (win=1, draw=.5)."""
    return 1.0 / (1.0 + 10 ** (-diff / 400.0))


def outcome_probs(r_h, r_a, home_adv=HOME_ADV, nu=NU, neutral=False):
    """Home / draw / away chances from two ratings (Davidson draw model)."""
    d = (r_h - r_a + (0 if neutral else home_adv)) / 400.0
    ph, pa = 10 ** (d / 2), 10 ** (-d / 2)
    pd_ = nu
    s = ph + pa + pd_
    return ph / s, pd_ / s, pa / s


def replay(games, k=K, home_adv=HOME_ADV, nu=NU):
    """games: chronological list of (date, home, away, hg, ag). Returns (ratings, [(pre-game probs, outcome index) per game])."""
    r, log = {}, []
    for _, h, a, hg, ag in games:
        rh, ra = r.get(h, START), r.get(a, START)
        p = outcome_probs(rh, ra, home_adv, nu)
        o = 0 if hg > ag else 1 if hg == ag else 2
        log.append((p, o))
        e = p[0] + 0.5 * p[1]
        s = 1.0 if o == 0 else 0.5 if o == 1 else 0.0
        gd = abs(hg - ag)
        mult = 1.0 if gd <= 1 else 1.5 if gd == 2 else (11 + gd) / 8.0     # bigger wins move ratings more
        delta = k * mult * (s - e)
        r[h], r[a] = rh + delta, ra - delta
    return r, log


def load_games(conn, today=None):
    """Every stored result (leagues, then cups), oldest first, with one spelling per club."""
    rows = [(d, h, a, hg, ag) for d, h, a, hg, ag in conn.execute("SELECT date, home, away, hg, ag FROM matches WHERE hg IS NOT NULL")]
    try:
        cups = [(d, h, a, hg, ag) for d, h, a, hg, ag in conn.execute("SELECT date, home, away, hg, ag FROM cup_games")]
    except Exception:
        cups = []
    names = Names({x for g in rows for x in g[1:3]})
    games = rows + [(d, names.canon(h), names.canon(a), hg, ag) for d, h, a, hg, ag in cups]
    if today:
        games = [g for g in games if g[0] < today]
    games.sort(key=lambda g: g[0])
    return games, names


def ratings(conn, today=None):
    games, names = load_games(conn, today)
    if not games:
        return {}, names
    return replay(games)[0], names


def line(conn, home, away, today=None):
    """{'h','d','a','rh','ra'} for a game, or None when either club has never been rated."""
    r, names = ratings(conn, today)
    h, a = names.canon(home), names.canon(away)
    if h not in r or a not in r:
        return None
    ph, pd_, pa = outcome_probs(r[h], r[a])
    return {"h": ph, "d": pd_, "a": pa, "rh": r[h], "ra": r[a]}


def parse_espn_events(events, league):
    out = []
    for e in events:
        if not (e.get("status") or {}).get("type", {}).get("completed"):
            continue
        s = {x["homeAway"]: x for x in (e.get("competitions") or [{}])[0].get("competitors", [])}
        try:
            hg, ag = int(s["home"]["score"]), int(s["away"]["score"])
        except (KeyError, TypeError, ValueError):
            continue
        out.append({"date": e["date"][:10], "league": league, "home": s["home"]["team"]["displayName"], "away": s["away"]["team"]["displayName"], "hg": hg, "ag": ag})
    return out


def run_cups(conn, fetch, today, months=14):
    """Read the last `months` months of the European cups from ESPN (one request per cup per month) and store them."""
    import json
    conn.executescript(CUP_SCHEMA)
    y, m = int(today[:4]), int(today[5:7])
    added, errs = 0, []
    for _ in range(months):
        for lg, code in CUPS.items():
            try:
                part = parse_espn_events(json.loads(fetch(f"{ESPN_SOCCER}/{code}/scoreboard?dates={y}{m:02d}", headers=UA)).get("events", []), lg)
            except Exception as err:
                errs.append(f"{lg} {y}-{m:02d}: {err}")
                continue
            for r in part:
                added += conn.execute("INSERT OR IGNORE INTO cup_games VALUES (?,?,?,?,?,?)",
                                      (r["date"], r["league"], r["home"], r["away"], r["hg"], r["ag"])).rowcount
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        if len(errs) > 6:
            break
    conn.commit()
    return added, errs

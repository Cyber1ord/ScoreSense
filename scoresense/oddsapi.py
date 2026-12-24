"""The Odds API (free plan, 500 credits a month): upcoming games with bookmaker 1X2 odds.
One call per competition costs 1 credit (1 market x 1 region), so a refresh uses about 7."""
import json
from datetime import datetime

from scoresense.sources import get_setting, set_setting

BASE = "https://api.the-odds-api.com/v4"
SPORTS = {   # sport key -> our league code, or "OA:<name>" where the app has no past results to model from
    "soccer_uefa_champs_league": "OA:UEFA Champions League", "soccer_uefa_europa_league": "OA:UEFA Europa League",
    "soccer_epl": "E0", "soccer_spain_la_liga": "SP1", "soccer_germany_bundesliga": "D1",
    "soccer_italy_serie_a": "I1", "soccer_france_ligue_one": "F1"}
MONTH_CAP = 480   # keep a little under the free 500

# The Odds API spells some clubs differently from football-data (the names the model learned). Best effort:
# a name missing here shows in Settings under "team names to match" so you can fix it by hand.
ALIASES = {
    "Manchester United": "Man United", "Manchester City": "Man City", "Nottingham Forest": "Nott'm Forest",
    "Newcastle United": "Newcastle", "Tottenham Hotspur": "Tottenham", "Wolverhampton Wanderers": "Wolves",
    "West Ham United": "West Ham", "Brighton and Hove Albion": "Brighton", "Leeds United": "Leeds", "AFC Bournemouth": "Bournemouth",
    "Leicester City": "Leicester", "Atlético Madrid": "Ath Madrid", "Athletic Bilbao": "Ath Bilbao", "Real Betis": "Betis",
    "Real Sociedad": "Sociedad", "Rayo Vallecano": "Vallecano", "Celta Vigo": "Celta", "Espanyol": "Espanol", "RCD Espanyol de Barcelona": "Espanol",
    "Deportivo Alavés": "Alaves", "Borussia Dortmund": "Dortmund", "Borussia Monchengladbach": "M'gladbach",
    "Bayer Leverkusen": "Leverkusen", "Eintracht Frankfurt": "Ein Frankfurt", "Hamburger SV": "Hamburg",
    "1. FC Heidenheim": "Heidenheim", "1. FC Union Berlin": "Union Berlin", "FSV Mainz 05": "Mainz", "FC St. Pauli": "St Pauli",
    "1. FC Köln": "FC Koln", "Inter Milan": "Inter", "AC Milan": "Milan", "AS Roma": "Roma", "Hellas Verona": "Verona",
    "Paris Saint Germain": "Paris SG", "Paris Saint-Germain": "Paris SG", "Olympique Marseille": "Marseille",
    "Olympique Lyonnais": "Lyon", "AS Monaco": "Monaco", "OGC Nice": "Nice", "RC Lens": "Lens", "Stade Brestois 29": "Brest",
    # openfootball / Odds API long names for Serie A, and other long club names
    "AC Monza": "Monza", "ACF Fiorentina": "Fiorentina", "Atalanta BC": "Atalanta", "Bologna FC 1909": "Bologna",
    "Cagliari Calcio": "Cagliari", "Como 1907": "Como", "FC Internazionale Milano": "Inter", "Genoa CFC": "Genoa",
    "Juventus FC": "Juventus", "SS Lazio": "Lazio", "US Lecce": "Lecce", "SSC Napoli": "Napoli", "Parma Calcio 1913": "Parma",
    "Pisa SC": "Pisa", "US Sassuolo Calcio": "Sassuolo", "Torino FC": "Torino", "Udinese Calcio": "Udinese",
    "Hellas Verona FC": "Verona", "US Cremonese": "Cremonese", "AS Roma": "Roma", "Venezia FC": "Venezia",
    "Empoli FC": "Empoli", "Brighton & Hove Albion": "Brighton", "Wolverhampton Wanderers FC": "Wolves"}


def redact(err, key):
    """Error texts can contain the web address, and the key is in it."""
    return str(err).replace(key, "…") if key else str(err)


def parse_events(text, league):
    """Games that have not started, with the average 1X2 odds across bookmakers (None if any side is missing)."""
    data = json.loads(text)
    if isinstance(data, dict):
        raise ValueError(data.get("message") or "unexpected reply")
    now, out = datetime.now().astimezone(), []
    for e in data:
        when = datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")).astimezone()
        if when <= now:
            continue
        home, away, prices = e["home_team"], e["away_team"], {"h": [], "d": [], "a": []}
        best = {"h": (0.0, ""), "d": (0.0, ""), "a": (0.0, "")}   # highest price on each side, and who offers it
        for b in e.get("bookmakers", []):
            for m in b.get("markets", []):
                if m.get("key") != "h2h":
                    continue
                for o in m.get("outcomes", []):
                    k = "h" if o["name"] == home else "a" if o["name"] == away else "d" if o["name"] == "Draw" else None
                    if k and float(o["price"]) > 1:
                        prices[k].append(float(o["price"]))
                        if float(o["price"]) > best[k][0]:
                            best[k] = (float(o["price"]), b.get("title") or b.get("key") or "")
        avg = [round(sum(v) / len(v), 3) if v else None for v in (prices["h"], prices["d"], prices["a"])]
        if None in avg:
            avg = [None] * 3
        out.append(dict(date=when.date().isoformat(), time=when.strftime("%H:%M"), league=league, home=home, away=away,
                        odds_h=avg[0], odds_d=avg[1], odds_a=avg[2],
                        best_h=best["h"][0] or None, best_d=best["d"][0] or None, best_a=best["a"][0] or None,
                        best_bk="|".join(best[k][1].replace("|", "/") for k in "hda")))
    return out


BEST_SCHEMA = """
CREATE TABLE IF NOT EXISTS fixture_best (
    date TEXT, home TEXT, away TEXT, best_h REAL, best_d REAL, best_a REAL, best_bk TEXT,
    UNIQUE(date, home, away)
);
CREATE TABLE IF NOT EXISTS fixture_best_seen (date TEXT, home TEXT, away TEXT, seen TEXT, UNIQUE(date, home, away));
"""
BB_SPORTS = {"basketball_nba": "NBA", "basketball_euroleague": "EuroLeague", "basketball_ncaab": "NCAA", "basketball_wnba": "WNBA"}
BB_SCHEMA = """
CREATE TABLE IF NOT EXISTS bb_odds (
    date TEXT, league TEXT, home TEXT, away TEXT, odds_h REAL, odds_a REAL, saved_at TEXT,
    UNIQUE(date, home, away)
);
"""

BBL_SCHEMA = """
CREATE TABLE IF NOT EXISTS bb_lines (
    date TEXT, home TEXT, away TEXT, kind TEXT, line REAL, price_a REAL, price_b REAL, saved_at TEXT,
    UNIQUE(date, home, away, kind)
);
"""


def _consensus(points):
    """The line most bookmakers offer (the most common value; the middle one on a tie)."""
    if not points:
        return None
    best = max(set(points), key=lambda v: (points.count(v), -abs(v - sorted(points)[len(points) // 2])))
    return best


def parse_bb_lines(e, home, away):
    """Total-points and handicap lines of one event: {'total': (line, over, under), 'spread': (home line, home price, away price)}, averaged at the common line."""
    tot, spr = [], []
    for b in e.get("bookmakers", []):
        for m in b.get("markets", []):
            outs = m.get("outcomes", [])
            try:
                if m.get("key") == "totals":
                    o = next(x for x in outs if str(x["name"]).lower() == "over")
                    u = next(x for x in outs if str(x["name"]).lower() == "under")
                    if float(o["price"]) > 1 and float(u["price"]) > 1 and float(o["point"]) == float(u["point"]):
                        tot.append((float(o["point"]), float(o["price"]), float(u["price"])))
                elif m.get("key") == "spreads":
                    h = next(x for x in outs if x["name"] == home)
                    a = next(x for x in outs if x["name"] == away)
                    if float(h["price"]) > 1 and float(a["price"]) > 1 and float(h["point"]) == -float(a["point"]):
                        spr.append((float(h["point"]), float(h["price"]), float(a["price"])))
            except (StopIteration, KeyError, ValueError, TypeError):
                continue
    out = {}
    for kind, rows in (("total", tot), ("spread", spr)):
        line = _consensus([r[0] for r in rows])
        if line is not None:
            same = [r for r in rows if r[0] == line]
            out[kind] = (line, round(sum(r[1] for r in same) / len(same), 3), round(sum(r[2] for r in same) / len(same), 3))
    return out


def parse_bb_events(text, league):
    """Basketball games not yet started, with the average two-way (winner) odds across bookmakers."""
    data = json.loads(text)
    if isinstance(data, dict):
        raise ValueError(data.get("message") or "unexpected reply")
    now, out = datetime.now().astimezone(), []
    for e in data:
        when = datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")).astimezone()
        if when <= now:
            continue
        home, away, prices = e["home_team"], e["away_team"], {"h": [], "a": []}
        for b in e.get("bookmakers", []):
            for m in b.get("markets", []):
                if m.get("key") != "h2h":
                    continue
                for o in m.get("outcomes", []):
                    k = "h" if o["name"] == home else "a" if o["name"] == away else None
                    if k and float(o["price"]) > 1:
                        prices[k].append(float(o["price"]))
        if prices["h"] and prices["a"]:
            out.append(dict(date=when.date().isoformat(), league=league, home=home, away=away,
                            odds_h=round(sum(prices["h"]) / len(prices["h"]), 3), odds_a=round(sum(prices["a"]) / len(prices["a"]), 3),
                            lines=parse_bb_lines(e, home, away)))
    return out


def run_oddsapi_basketball(conn, fetch, today, url=BASE):
    """Basketball odds: one credit per league. Saved in bb_odds. Returns (games saved, errors)."""
    key = get_setting(conn, "oddsapi_key")
    if not key:
        return 0, []
    conn.executescript(BB_SCHEMA)
    conn.executescript(BBL_SCHEMA)
    ck = f"oa_calls_{today[:7]}"
    used = int(get_setting(conn, ck, "0") or 0)
    saved, errs = 0, []
    for sport, league in BB_SPORTS.items():
        if used + 3 > MONTH_CAP:       # winner, total points and handicap: 3 credits a league
            errs.append("basketball odds: monthly credit limit reached")
            break
        used += 3
        set_setting(conn, ck, str(used))
        try:
            for r in parse_bb_events(fetch(f"{url.rstrip('/')}/sports/{sport}/odds?regions=eu&markets=h2h,totals,spreads&oddsFormat=decimal&apiKey={key}"), league):
                for kind, (line, pa, pb) in r["lines"].items():
                    if conn.execute("UPDATE bb_lines SET line=?, price_a=?, price_b=?, saved_at=? WHERE date=? AND home=? AND away=? AND kind=?",
                                    (line, pa, pb, today, r["date"], r["home"], r["away"], kind)).rowcount == 0:
                        conn.execute("INSERT OR IGNORE INTO bb_lines VALUES (?,?,?,?,?,?,?,?)", (r["date"], r["home"], r["away"], kind, line, pa, pb, today))
                if conn.execute("UPDATE bb_odds SET odds_h=?, odds_a=?, saved_at=? WHERE date=? AND home=? AND away=?",
                                (r["odds_h"], r["odds_a"], today, r["date"], r["home"], r["away"])).rowcount == 0:
                    conn.execute("INSERT OR IGNORE INTO bb_odds VALUES (?,?,?,?,?,?,?)",
                                 (r["date"], r["league"], r["home"], r["away"], r["odds_h"], r["odds_a"], today))
                saved += 1
        except Exception as err:
            msg = redact(err, key)
            if "404" not in msg and "422" not in msg:     # a league out of season is not an error
                errs.append(f"{sport}: {msg}")
            if "401" in msg or "nauthorized" in msg:
                break
    conn.commit()
    return saved, errs


def run_oddsapi(conn, fetch, today, url=BASE):
    """Download upcoming games and odds. Returns (rows, status, errors); the caller saves the rows."""
    key = get_setting(conn, "oddsapi_key")
    if not key:
        return [], "no API key saved yet (Settings, The Odds API key)", []
    ck = f"oa_calls_{today[:7]}"
    used = int(get_setting(conn, ck, "0") or 0)
    rows, errs, calls = [], [], 0
    for sport, league in SPORTS.items():
        if used >= MONTH_CAP:
            errs.append("stopped: monthly credit limit reached")
            break
        used, calls = used + 1, calls + 1
        set_setting(conn, ck, str(used))
        try:
            rows += parse_events(fetch(f"{url.rstrip('/')}/sports/{sport}/odds?regions=eu&markets=h2h&oddsFormat=decimal&apiKey={key}"), league)
        except Exception as err:
            msg = redact(err, key)
            errs.append(f"{sport}: {msg}")
            if "401" in msg or "nauthorized" in msg:
                break   # a wrong key will fail every call: stop spending credits
    priced = sum(1 for r in rows if r["odds_h"])
    return rows, f"{len(rows)} upcoming games, {priced} with odds · {calls} credits used now, {used} of 500 this month (counted by this app)", errs

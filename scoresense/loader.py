"""Download and read football data from football-data.co.uk.

The network is only touched inside refresh(), which the Refresh button calls.
"""
import threading
import csv
import json
from concurrent.futures import ThreadPoolExecutor
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import requests

from scoresense import kickoff

LEAGUE_NAMES = {
    "E0": "England · Premier League", "E1": "England · Championship", "E2": "England · League One",
    "E3": "England · League Two", "EC": "England · National League", "SC0": "Scotland · Premiership",
    "SC1": "Scotland · Championship", "SP1": "Spain · La Liga", "SP2": "Spain · Segunda", "D1": "Germany · Bundesliga",
    "D2": "Germany · 2. Bundesliga", "I1": "Italy · Serie A", "I2": "Italy · Serie B", "F1": "France · Ligue 1",
    "F2": "France · Ligue 2", "N1": "Netherlands · Eredivisie", "B1": "Belgium · Pro League",
    "P1": "Portugal · Primeira Liga", "T1": "Turkey · Super Lig", "G1": "Greece · Super League"}
CORE = ("E0", "SP1", "D1", "I1")   # these get five seasons of history, the rest three (faster refresh)
RESULTS_URL = "https://www.football-data.co.uk/mmz4281/{season}/{league}.csv"
FIXTURES_URL = "https://www.football-data.co.uk/fixtures.csv"

# CLOSING odds columns (the fair benchmark), best source first: Pinnacle, average, Bet365.
RESULT_ODDS = [
    ("PSC", ("PSCH", "PSCD", "PSCA")),
    ("AvgC", ("AvgCH", "AvgCD", "AvgCA")),
    ("B365C", ("B365CH", "B365CD", "B365CA")),
]
# OPENING odds (what you could have bet at earlier in the week), kept separately.
OPEN_ODDS = [
    ("PS", ("PSH", "PSD", "PSA")),
    ("Avg", ("AvgH", "AvgD", "AvgA")),
    ("B365", ("B365H", "B365D", "B365A")),
]
FIXTURE_ODDS = [
    ("PS", ("PSH", "PSD", "PSA")),
    ("Avg", ("AvgH", "AvgD", "AvgA")),
    ("B365", ("B365H", "B365D", "B365A")),
]


# Over/Under 2.5 goals prices on the fixtures feed (over, under), best source first
FIXTURE_OU = [("Avg", ("Avg>2.5", "Avg<2.5")), ("B365", ("B365>2.5", "B365<2.5"))]


@dataclass
class RefreshReport:
    rows_added: int = 0
    unknown_names: list = field(default_factory=list)  # team names we could not match
    errors: list = field(default_factory=list)  # one line per failed download
    status: dict = field(default_factory=dict)  # source name -> one line of what it found


def _to_iso(text: str):
    """'05/12/2026' or '05/12/26' -> '2026-12-05'. None if it is not a date."""
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(text.strip(), fmt).date().isoformat()
        except ValueError:
            pass
    return None


def _number(text):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if value > 1.0 else None  # decimal odds are always above 1


def _pick_odds(row: dict, sources):
    """Return (home, draw, away, source_name) from the first source with all 3 odds."""
    for name, (h, d, a) in sources:
        values = [_number(row.get(h)), _number(row.get(d)), _number(row.get(a))]
        if all(v is not None for v in values):
            return values[0], values[1], values[2], name
    return None, None, None, None


def _count(text):
    try:
        return int(float(text))
    except (TypeError, ValueError):
        return None


def _rows(text: str):
    # utf-8 files from this site sometimes start with an invisible BOM character
    return csv.DictReader(text.lstrip("﻿").splitlines())


def parse_results_csv(text: str, league: str, season: str) -> list:
    """Played matches only. A match with no score (postponed) is skipped."""
    out = []
    for row in _rows(text):
        day = _to_iso(row.get("Date") or "")
        home, away = (row.get("HomeTeam") or "").strip(), (row.get("AwayTeam") or "").strip()
        try:
            hg, ag = int(row.get("FTHG")), int(row.get("FTAG"))
        except (TypeError, ValueError):
            continue
        if not (day and home and away):
            continue
        odds_h, odds_d, odds_a, src = _pick_odds(row, RESULT_ODDS)
        op_h, op_d, op_a, op_src = _pick_odds(row, OPEN_ODDS)
        out.append(dict(date=day, league=league, season=season, home=home, away=away,
                        hg=hg, ag=ag, odds_h=odds_h, odds_d=odds_d, odds_a=odds_a, odds_src=src,
                        shots_h=_count(row.get("HS")), shots_a=_count(row.get("AS")),
                        sot_h=_count(row.get("HST")), sot_a=_count(row.get("AST")),
                        op_h=op_h, op_d=op_d, op_a=op_a, op_src=op_src,
                        hthg=_count(row.get("HTHG")), htag=_count(row.get("HTAG")),   # half-time goals
                        c_h=_count(row.get("HC")), c_a=_count(row.get("AC")), yc_h=_count(row.get("HY")), yc_a=_count(row.get("AY")),
                        rc_h=_count(row.get("HR")), rc_a=_count(row.get("AR")), f_h=_count(row.get("HF")), f_a=_count(row.get("AF"))))
    return out


def parse_fixtures_csv(text: str) -> list:
    out = []
    for row in _rows(text):
        day = _to_iso(row.get("Date") or "")
        home, away = (row.get("HomeTeam") or "").strip(), (row.get("AwayTeam") or "").strip()
        if not (day and home and away):
            continue
        odds_h, odds_d, odds_a, _ = _pick_odds(row, FIXTURE_ODDS)
        ou_over = ou_under = None
        for _src, (co, cu) in FIXTURE_OU:
            o, u = _number(row.get(co)), _number(row.get(cu))
            if o and u:
                ou_over, ou_under = o, u
                break
        top = [_number(row.get(c)) for c in ("MaxH", "MaxD", "MaxA")]      # the market's highest price (no bookmaker named): the only one that covers the lower divisions
        out.append(dict(date=day, time=kickoff.to_phone(day, row.get("Time"), "uk"), league=row.get("Div") or "",
                        home=home, away=away, odds_h=odds_h, odds_d=odds_d, odds_a=odds_a, ou_over=ou_over, ou_under=ou_under,
                        best={k: (p, "") for k, p in zip("hda", top)} if all(top) else None))
    return out


def canonical(conn, name: str) -> str:
    """Our standard spelling of a team name (from the aliases table)."""
    row = conn.execute("SELECT canonical FROM aliases WHERE alias = ?", (name,)).fetchone()
    return row["canonical"] if row else name


def default_seasons(today: date) -> tuple:
    """Last five season codes, oldest first. A season starts in July/August."""
    start = today.year if today.month >= 7 else today.year - 1
    return tuple(f"{s % 100:02d}{(s + 1) % 100:02d}" for s in range(start - 4, start + 1))


def _http_get(url: str, headers=None) -> str:
    response = requests.get(url, headers=headers, timeout=8 if "vitibet.com" in url else 30)   # a site that is down should not hold up the whole refresh
    response.raise_for_status()
    return response.content.decode("utf-8-sig", errors="replace")


OPENFOOTBALL_URL = "https://raw.githubusercontent.com/openfootball/football.json/master/{season}/{code}.json"
OPENFOOTBALL_CODE = {"E0": "en.1", "SP1": "es.1", "D1": "de.1", "I1": "it.1"}
LEGACY_SOURCES = [{"name": "football-data results", "kind": "results_csv", "url": RESULTS_URL},
                  {"name": "football-data fixtures", "kind": "fixtures_csv", "url": FIXTURES_URL}]
KIND_ORDER = {"results_csv": 0, "fixtures_csv": 1, "openfootball": 2, "oddsapi": 3, "propline": 3, "vitibet": 4, "basketball": 5, "cups": 6, "espnleagues": 7, "small_csv": 7.5, "fpl": 8, "sofascore": 9, "apifootball": 10}   # results first: they teach us the team names


def long_season(today: date) -> str:
    """'2026-27' style season name for openfootball."""
    start = today.year if today.month >= 7 else today.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def _clean(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"\b(fc|afc|cf|sc|ac|as|ssc|us|1\.)\b", " ", text)
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def parse_openfootball(text: str, league: str) -> list:
    """Games with no final score yet, as fixtures (this feed has no odds)."""
    out = []
    data = json.loads(text)
    games = data.get("matches", []) if isinstance(data, dict) else data if isinstance(data, list) else []
    for m in games:
        if not isinstance(m, dict):
            continue
        score = m.get("score")
        played = bool(score.get("ft")) if isinstance(score, dict) else bool(score)   # some games hold the score as a plain list
        if played or not (m.get("date") and m.get("team1") and m.get("team2")):
            continue
        out.append(dict(date=m["date"], time=kickoff.to_phone(m["date"], m.get("time"), "uk" if league == "E0" else "cet"), league=league, home=m["team1"].strip(),
                        away=m["team2"].strip(), odds_h=None, odds_d=None, odds_a=None))
    return out


def _span(dates: list) -> str:
    return f"{min(dates)} to {max(dates)}" if dates else "no dates"


FOOTBALL_KINDS = {"results_csv", "fixtures_csv", "openfootball", "oddsapi", "propline", "vitibet", "cups", "espnleagues", "small_csv", "fpl", "sofascore", "apifootball"}
BASKETBALL_KINDS = {"basketball", "oddsapi", "vitibet"}
SCORE_KINDS = {"results_csv", "openfootball", "espnleagues", "basketball", "vitibet"}


def run_mood(conn, fetch=None, today=None):
    """The slow news-mood feed, read after a refresh while the pages are already up. Does nothing when the source is off."""
    from scoresense import buzz
    src = conn.execute("SELECT id FROM sources WHERE kind='gdelt' AND enabled=1").fetchone()
    if not src:
        return None
    n, status, errs = buzz.run(conn, fetch or _http_get, today or date.today().isoformat())
    status += f" · {len(errs)} problem(s): {errs[0]}" if errs else ""
    conn.execute("UPDATE sources SET last_status=?, last_run=? WHERE id=?", (status, datetime.now().strftime("%Y-%m-%d %H:%M"), src[0]))
    conn.commit()
    return n


def refresh(conn, leagues=tuple(LEAGUE_NAMES), seasons=None, fetch=None, sources=None, scope="all") -> RefreshReport:
    """Download from each source, save what it finds, and report what happened per source.
    scope: "football" or "basketball" refreshes only that sport; "all" does both; "full" is "all" and also re-downloads every old season.
    Without a "full" scope, a league that already has older seasons stored downloads only its newest season."""
    raw_fetch = fetch or _http_get

    owner = threading.get_ident()

    def fetch(*a, **k):   # save what is pending before every download, so no write lock is held while a slow download runs
        if threading.get_ident() == owner:   # parallel downloads run in helper threads, which must not touch the connection
            conn.commit()
        return raw_fetch(*a, **k)

    conn.commit()
    today = date.today()
    from scoresense import names as _names, onegame
    explicit_seasons = bool(seasons)
    seasons = seasons or default_seasons(today)
    football, basketball = scope != "basketball", scope != "football"
    sources = sorted(sources if sources is not None else LEGACY_SOURCES, key=lambda s: KIND_ORDER.get(s["kind"], 9))
    sources = [s for s in sources if (football and s["kind"] in FOOTBALL_KINDS) or (basketball and s["kind"] in BASKETBALL_KINDS) or s["kind"] not in FOOTBALL_KINDS | BASKETBALL_KINDS]
    if scope == "scores":      # light re-check: only the sources that carry finished scores
        sources = [s for s in sources if s["kind"] in SCORE_KINDS]
    sources = [s for s in sources if s["kind"] not in ("gdelt", "sporty")]      # both ask slowly, one question at a time: read after the refresh, so nobody waits for them
    report = RefreshReport()
    known, alias_clean = {}, {}

    def reload_names():
        """Names we hold from past results. Looked up again before every source: the first Refresh starts with none,
        and the results downloaded a moment ago must already count for the fixtures that follow."""
        known.clear(); alias_clean.clear()
        known.update({_clean(r[0]): r[0] for r in conn.execute(
            "SELECT home FROM matches WHERE league NOT LIKE 'EX:%' UNION SELECT away FROM matches WHERE league NOT LIKE 'EX:%'")})   # ESPN-league names never rename football-data ones
        alias_clean.update({_clean(r[0]): r[1] for r in conn.execute("SELECT alias, canonical FROM aliases")})

    def canon_name(name):
        n = canonical(conn, name)
        c = _clean(n)
        if c in known:
            return known[c]
        if c in alias_clean:                      # the alias list spells it without "FC", "&" and so on
            return known.get(_clean(alias_clean[c]), alias_clean[c])
        toks = set(c.split())
        hits = {v for k, v in known.items() if k and set(k.split()) <= toks}   # "Brighton" inside "Brighton Hove Albion"
        also = {known.get(_clean(v), v) for k, v in alias_clean.items() if k and set(k.split()) <= toks}      # but "RCD Espanyol de Barcelona" holds two clubs: no guess then
        return hits.pop() if len(hits) == 1 and also <= hits else n

    def canon(r):
        r["home"], r["away"] = canon_name(r["home"]), canon_name(r["away"])

    def listed_as(r, listed):
        """The listed game a row of an odds feed means. The row takes its names, and its sides where the feed has them the wrong way round."""
        if onegame.in_our_names(r["league"]):
            canon(r)
        same = conn.execute("SELECT date, home, away FROM fixtures WHERE home=? AND away=? AND ABS(julianday(date)-julianday(?))<=1", (r["home"], r["away"], r["date"])).fetchone()
        if not same:
            same, way = listed.find(r)
            if same:
                if way < 0:
                    onegame.turn(r)
                r["home"], r["away"] = same["home"], same["away"]
        return same

    def save(table: str, rows: list, named=False) -> int:
        added = 0
        for r in rows:
            if not named:
                canon(r)
            cur = conn.execute(f"INSERT OR IGNORE INTO {table} ({', '.join(r)}) VALUES ({', '.join('?' for _ in r)})", list(r.values()))
            added += cur.rowcount
            if table == "matches" and not cur.rowcount:   # already stored: fill in the extra facts and the closing odds
                conn.execute("UPDATE matches SET shots_h=?, shots_a=?, sot_h=?, sot_a=?, op_h=?, op_d=?, op_a=?, op_src=?, "
                             "odds_h=?, odds_d=?, odds_a=?, odds_src=?, hthg=COALESCE(?, hthg), htag=COALESCE(?, htag), "
                             "c_h=COALESCE(?, c_h), c_a=COALESCE(?, c_a), yc_h=COALESCE(?, yc_h), yc_a=COALESCE(?, yc_a), rc_h=COALESCE(?, rc_h), "
                             "rc_a=COALESCE(?, rc_a), f_h=COALESCE(?, f_h), f_a=COALESCE(?, f_a) WHERE date=? AND home=? AND away=?",
                             (r["shots_h"], r["shots_a"], r["sot_h"], r["sot_a"], r["op_h"], r["op_d"], r["op_a"], r["op_src"],
                              r["odds_h"], r["odds_d"], r["odds_a"], r["odds_src"], r.get("hthg"), r.get("htag"),
                              r.get("c_h"), r.get("c_a"), r.get("yc_h"), r.get("yc_a"), r.get("rc_h"), r.get("rc_a"), r.get("f_h"), r.get("f_a"),
                              r["date"], r["home"], r["away"]))
        report.rows_added += added
        conn.commit()   # never hold the database locked while the next download runs (slow phone data)
        return added

    fixtures = []
    for src in sources:
        errs = []
        reload_names()
        try:
            if src["kind"] == "results_csv":
                parsed = 0
                jobs = []
                for league in leagues:
                    wanted = seasons if league in CORE else seasons[-3:]
                    stored_older = conn.execute("SELECT COUNT(*) FROM matches WHERE league=? AND season<?", (league, wanted[-1])).fetchone()[0]
                    if not explicit_seasons and scope != "full" and stored_older >= 50:
                        wanted = wanted[-1:]          # old seasons are already here and rarely change: fetch only the newest
                    jobs += [(league, season, src["url"].format(season=season, league=league)) for season in wanted]

                def get_one(job):
                    try:
                        return job, fetch(job[2]), None
                    except Exception as err:   # one bad download must not stop the rest
                        return job, None, f"{job[2]}: {err}"
                with ThreadPoolExecutor(8) as pool:
                    downloaded = list(pool.map(get_one, jobs))
                for (league, season, url), text, err in downloaded:
                    if err:
                        errs.append(err)
                        continue
                    try:
                        rows = parse_results_csv(text, league, season)
                        parsed += len(rows)
                        save("matches", rows)
                    except Exception as e:
                        errs.append(f"{url}: {e}")
                status = f"{parsed} played matches read"
            elif src["kind"] == "fixtures_csv":
                from scoresense import extlines, oddsapi, propline
                rows = parse_fixtures_csv(fetch(src["url"]))
                ours = [f for f in rows if f["league"] in leagues]
                ou = [(f.pop("ou_over", None), f.pop("ou_under", None)) for f in ours]   # kept in their own tables
                tops = [f.pop("best", None) for f in ours]
                save("fixtures", ours)
                onegame.follow(conn, ours, today.isoformat(), days=21)
                conn.executescript(oddsapi.BEST_SCHEMA)
                for f, top in zip(ours, tops):
                    propline.save_best(conn, f["date"], f["home"], f["away"], top)
                for f, (o, u) in zip(ours, ou):
                    if o and u:
                        conn.execute("INSERT OR REPLACE INTO fixture_ou VALUES (?,?,?,?,?)", (f["date"], f["home"], f["away"], o, u))
                for f in ours:  # odds move between refreshes: keep the newest
                    conn.execute("UPDATE fixtures SET odds_h=?, odds_d=?, odds_a=?, time=COALESCE(NULLIF(?, ''), time) WHERE date=? AND home=? AND away=?",
                                 (f["odds_h"], f["odds_d"], f["odds_a"], f["time"], f["date"], f["home"], f["away"]))
                    if f["odds_h"]:
                        conn.execute("INSERT OR REPLACE INTO fixture_odds_src VALUES (?,?,?,?)", (f["date"], f["home"], f["away"], "football-data"))
                        from scoresense import extlines
                        extlines.record_odds(conn, "football-data", f["date"], f["home"], f["away"], f["odds_h"], f["odds_d"], f["odds_a"])
                fixtures += ours
                up = [f for f in ours if f["date"] >= today.isoformat()]
                status = f"{len(rows)} rows, {len(ours)} in your leagues, {len(up)} upcoming ({_span([f['date'] for f in ours])})"
            elif src["kind"] == "openfootball":
                allf = []
                for league in leagues:
                    code = OPENFOOTBALL_CODE.get(league)
                    if not code:
                        continue
                    url = src["url"].format(season=long_season(today), code=code)
                    try:
                        allf += parse_openfootball(fetch(url), league)
                    except Exception as err:
                        errs.append(f"{url}: {err}")
                save("fixtures", allf)
                onegame.follow(conn, allf, today.isoformat())
                _names.drop_misread(conn, allf, today.isoformat())
                conn.executemany("UPDATE fixtures SET time=? WHERE date=? AND home=? AND away=?", [(f["time"], f["date"], f["home"], f["away"]) for f in allf if f["time"]])
                fixtures += allf
                up = [f for f in allf if f["date"] >= today.isoformat()]
                status = f"{len(allf)} games without a score, {len(up)} upcoming ({_span([f['date'] for f in allf])})"
            elif src["kind"] == "fpl":
                from scoresense import fpl
                n, errs = fpl.run_fpl(conn, fetch, today.isoformat())
                status = f"{n} Premier League players flagged as not fully fit"
            elif src["kind"] == "cups":
                from scoresense import elo
                have = conn.execute("SELECT COUNT(*) FROM cup_games").fetchone()[0] if conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='cup_games'").fetchone() else 0
                n, errs = elo.run_cups(conn, fetch, today.isoformat(), months=2 if have else 14)
                status = f"{n} new European cup results ({'last 2 months' if have else 'last 14 months'})"
                report.rows_added += n
            elif src["kind"] == "espnleagues":
                from scoresense import espnleagues
                have = conn.execute("SELECT COUNT(*) FROM matches WHERE league LIKE 'EX:%'").fetchone()[0]
                facts_done = conn.execute("SELECT value FROM settings WHERE key='espn_facts_v1'").fetchone()
                # games saved before the shots/cards/half-goals columns existed get them once, from a full re-read
                n_res, n_fx, status, errs = espnleagues.run_espn_leagues(conn, fetch, today.isoformat(), months_back=2 if have and facts_done else 9)
                if not errs:
                    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('espn_facts_v1', '1')")
                report.rows_added += n_res
            elif src["kind"] == "small_csv":
                from scoresense import smallleagues
                n, status, errs = smallleagues.run(conn, fetch, today.isoformat())      # after ESPN: these files put the prices on ESPN's games
                report.rows_added += n
            elif src["kind"] == "apifootball":
                from scoresense import apifootball
                n, status, errs = apifootball.run(conn, fetch, today.isoformat(), apifootball.key_from(conn))
                report.rows_added += n
            elif src["kind"] == "sofascore":
                from scoresense import extlines
                n, status, errs = extlines.run_sofascore(conn, fetch, today.isoformat())
            elif src["kind"] == "propline":
                from scoresense import extlines, propline
                rows, status, errs = propline.run(conn, fetch, today.isoformat(), url=src["url"])
                matched, missed, added = 0, [], 0
                from scoresense.fixtures import _team_league
                listed = onegame.Listed(conn, onegame.coming(conn, today.isoformat())) if rows else None
                for r in rows:
                    r["league"] = lg = propline.league_for(r.get("sport"))
                    same = listed_as(r, listed)
                    if not same:       # PropLine lists a game we do not have: add it, with PropLine's own average prices
                        if not r.get("odds"):
                            missed.append(f"{r['home']} v {r['away']}")
                            continue
                        if lg.startswith("OA:") and lg not in onegame.OWN and not onegame.CUP.search(lg):       # unmapped league: use the one both teams play in, when they share one
                            lh, la = _team_league(conn, r["home"]), _team_league(conn, r["away"])
                            lg = lh if lh and lh == la and not str(lh).startswith(("EX:", "OA:")) else lg
                        same = dict(date=r["date"], time=r["time"], league=lg, home=r["home"], away=r["away"], odds_h=r["odds"][0], odds_d=r["odds"][1], odds_a=r["odds"][2])
                        added += save("fixtures", [same], named=True)
                        listed.add(same)
                        conn.execute("INSERT OR REPLACE INTO fixture_odds_src VALUES (?,?,?,'propline')", (r["date"], r["home"], r["away"]))
                    elif r.get("odds") and conn.execute(       # where nobody else has a price PropLine's average is the price, and it follows the market
                            "UPDATE fixtures SET odds_h=?, odds_d=?, odds_a=? WHERE date=? AND home=? AND away=? AND (odds_h IS NULL AND league LIKE 'EX:%' OR EXISTS "
                            "(SELECT 1 FROM fixture_odds_src s WHERE s.date=fixtures.date AND s.home=fixtures.home AND s.away=fixtures.away AND s.src='propline'))",
                            (*r["odds"], same["date"], r["home"], r["away"])).rowcount:
                        conn.execute("INSERT OR REPLACE INTO fixture_odds_src VALUES (?,?,?,'propline')", (same["date"], r["home"], r["away"]))
                    matched += 1
                    propline.save_best(conn, same["date"], r["home"], r["away"], r.get("best"))
                    if r["all"]:
                        extlines.record_probs(conn, "propline", same["date"], r["home"], r["away"], *r["all"])
                    if r["pin"]:
                        extlines.record_probs(conn, "pinnacle", same["date"], r["home"], r["away"], *r["pin"])
                    if r["ou"] and not conn.execute("SELECT 1 FROM fixture_ou WHERE date=? AND home=? AND away=?", (same["date"], r["home"], r["away"])).fetchone():
                        conn.execute("INSERT INTO fixture_ou VALUES (?,?,?,?,?)", (same["date"], r["home"], r["away"], r["ou"][0], r["ou"][1]))   # only fills a gap, never replaces football-data's
                if rows:
                    status += f" · {matched - added} matched to games you already list, {added} new games added" + (f"; not matched (team names?): {', '.join(missed[:4])}{'…' if len(missed) > 4 else ''}" if missed else "")
            elif src["kind"] == "oddsapi":
                from scoresense.oddsapi import run_oddsapi
                rows, status, errs = run_oddsapi(conn, fetch, today.isoformat(), url=src["url"]) if football else ([], "football odds skipped (basketball refresh)", [])
                if "no API key" not in status and basketball:
                    from scoresense.oddsapi import run_oddsapi_basketball
                    nb, eb = run_oddsapi_basketball(conn, fetch, today.isoformat(), url=src["url"])
                    status += f" · basketball odds for {nb} games"
                    errs = list(errs) + eb
                added = 0
                listed = onegame.Listed(conn, onegame.coming(conn, today.isoformat())) if rows else None
                for r in rows:
                    same = listed_as(r, listed)   # already known from another source
                    best = {k: r.pop(k, None) for k in ("best_h", "best_d", "best_a", "best_bk")}   # highest prices live in their own table
                    day_ = same["date"] if same else r["date"]
                    if same and r["odds_h"]:
                        keep = conn.execute("SELECT 1 FROM fixture_odds_src WHERE date=? AND home=? AND away=? AND src='football-data'",
                                            (same["date"], r["home"], r["away"])).fetchone()      # football-data's (Pinnacle) price stays the main line
                        if not keep:
                            conn.execute("UPDATE fixtures SET odds_h=?, odds_d=?, odds_a=? WHERE home=? AND away=? AND date=?",
                                         (r["odds_h"], r["odds_d"], r["odds_a"], r["home"], r["away"], same["date"]))
                            conn.execute("DELETE FROM fixture_odds_src WHERE date=? AND home=? AND away=?", (same["date"], r["home"], r["away"]))      # no longer PropLine's
                    elif not same:
                        added += save("fixtures", [r], named=True)
                        listed.add(r)
                    if r["odds_h"]:
                        from scoresense import extlines
                        extlines.record_odds(conn, "oddsapi", day_, r["home"], r["away"], r["odds_h"], r["odds_d"], r["odds_a"])
                    if best["best_h"] or best["best_d"] or best["best_a"]:
                        conn.execute("DELETE FROM fixture_best WHERE date=? AND home=? AND away=?", (day_, r["home"], r["away"]))
                        conn.execute("INSERT INTO fixture_best VALUES (?,?,?,?,?,?,?)",
                                     (day_, r["home"], r["away"], best["best_h"], best["best_d"], best["best_a"], best["best_bk"]))
                        conn.execute("INSERT OR REPLACE INTO fixture_best_seen VALUES (?,?,?,?)", (day_, r["home"], r["away"], today.isoformat()))
                fixtures += rows
            elif src["kind"] == "basketball":
                from scoresense import bloader
                rows, status, errs = bloader.run_bball(conn, fetch, today.isoformat(), seasons=2 if conn.execute("SELECT COUNT(*) FROM bb_games").fetchone()[0] else 3)
                bloader.save(conn, rows)
                if scope != "scores":
                    from scoresense import bbinjuries
                    hurt, e2 = bbinjuries.run(conn, fetch, today.isoformat())
                    status += f" · {hurt} NBA/WNBA players on the injury list"
                    errs = list(errs) + e2
            elif src["kind"] == "vitibet":
                from scoresense import vitibet
                rows, status, errs = vitibet.run_vitibet(conn, fetch) if football else ([], "football tips skipped (basketball refresh)", [])
                for r in rows:
                    canon(r)
                vitibet.save(conn, rows, datetime.now().isoformat(timespec="seconds"))
                added = vitibet.add_missing_fixtures(conn, rows)
                if added:
                    status += f" · {added} games only Vitibet lists added"
                if basketball and not (football and status == "failed"):   # football tips just timed out: the same host will not answer for basketball either
                    try:   # basketball tips ride along with the same source; a failure here must not hide the football result
                        brows, bstatus, berrs = vitibet.run_basket(conn, fetch)
                        vitibet.save_basket(conn, brows, datetime.now().isoformat(timespec="seconds"))
                        status += " · " + bstatus
                        errs += berrs
                    except Exception as err:
                        errs.append(f"basketball: {err}")
            else:
                status = f"unknown source type {src['kind']}"
        except Exception as err:
            errs.append(f"{src['url']}: {err}")
            status = "failed"
        report.errors += errs
        report.status[src["name"]] = status + (f" · {len(errs)} problem(s): {errs[0]}" if errs else "")
        if src.get("id"):
            conn.execute("UPDATE sources SET last_status=?, last_run=? WHERE id=?",
                         (report.status[src["name"]], datetime.now().strftime("%Y-%m-%d %H:%M"), src["id"]))
        conn.commit()
    conn.commit()
    if football:
        try:
            from scoresense import extlines
            _names.tidy_fixtures(conn, today.isoformat())
            extlines.fill_closing(conn, (today - timedelta(days=21)).isoformat())      # lower-league results get the last price seen before kick-off
        except Exception as err:
            report.errors.append(f"tidying the game list: {err}")
    try:
        from scoresense import oddshist
        oddshist.record_all(conn, football, basketball)      # keep every price seen, as it was
    except Exception as err:
        report.errors.append(f"odds history: {err}")

    seen = {r[0] for r in conn.execute("SELECT home FROM matches UNION SELECT away FROM matches")}
    modelled = [f for f in fixtures if not str(f["league"]).startswith(("OA:", "EX:", "VB:"))]   # cup games have no past results to match: expected
    names = {f["home"] for f in modelled} | {f["away"] for f in modelled}
    report.unknown_names = sorted(names - seen)  # shown to the user to match by hand
    return report

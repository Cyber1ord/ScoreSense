"""More leagues from ESPN's free scoreboard: results (to learn each league) and upcoming games with the bookmaker's
1X2 and over/under prices when ESPN has posted them (usually a day or three before kickoff).
Games are stored under the league code "EX:<espn slug>" so each league gets its own model and is never mixed with football-data names."""
import json
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from scipy.optimize import brentq

from scoresense import names, onegame
from scoresense.divisions import is_cup
from scoresense.smallleagues import FILES, WHOLE

ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 12) ProofPick/1.0"}
LEAGUES = {   # ESPN slug -> name. Leagues football-data.co.uk already covers (England 1-5, Spain/Germany/Italy/France top two, Scotland top two...) are not repeated.
    "aus.1": "Australia · A-League", "den.1": "Denmark · Superliga", "den.2": "Denmark · 1st Division", "swe.1": "Sweden · Allsvenskan",
    "swe.2": "Sweden · Superettan", "nor.1": "Norway · Eliteserien", "nor.2": "Norway · 1. divisjon", "fin.1": "Finland · Veikkausliiga",
    "usa.1": "USA · MLS", "usa.usl.1": "USA · USL Championship", "mex.1": "Mexico · Liga MX", "mex.2": "Mexico · Expansión MX",
    "bra.1": "Brazil · Serie A", "bra.2": "Brazil · Serie B", "arg.1": "Argentina · Liga Profesional", "arg.2": "Argentina · Primera Nacional",
    "col.1": "Colombia · Primera A", "chi.1": "Chile · Primera", "uru.1": "Uruguay · Primera", "per.1": "Peru · Liga 1",
    "ecu.1": "Ecuador · LigaPro", "par.1": "Paraguay · Primera", "bol.1": "Bolivia · Liga Profesional", "ven.1": "Venezuela · Primera",
    "jpn.1": "Japan · J1 League", "chn.1": "China · Super League", "ind.1": "India · Super League", "tha.1": "Thailand · League 1",
    "idn.1": "Indonesia · Super League", "mys.1": "Malaysia · Super League", "rsa.1": "South Africa · Premiership",
    "nga.1": "Nigeria · NPFL", "gha.1": "Ghana · Premier League", "ned.2": "Netherlands · Eerste Divisie", "aut.1": "Austria · Bundesliga",
    "aut.2": "Austria · 2. Liga", "sui.1": "Switzerland · Super League", "sui.2": "Switzerland · Challenge League",
    "rus.1": "Russia · Premier League", "slv.1": "El Salvador · Primera", "sco.3": "Scotland · League One", "sco.4": "Scotland · League Two",
    "tur.2": "Turkey · 1. Lig", "ita.3": "Italy · Serie C", "rou.1": "Romania · Liga 1", "cze.1": "Czechia · First League",
    "isr.1": "Israel · Premier League", "cyp.1": "Cyprus · First Division", "irl.1": "Ireland · Premier Division",
    "pol.1": "Poland · Ekstraklasa", "wal.1": "Wales · Premier League", "nir.1": "Northern Ireland · Premiership",
    "crc.1": "Costa Rica · Primera", "gua.1": "Guatemala · Liga Nacional", "hon.1": "Honduras · Liga Nacional", "ksa.1": "Saudi Arabia · Pro League",
    "usa.usl.l1": "USA · USL League One",
    # cups and continental competitions (no football-data feed for these)
    "afc.champions": "Asia · AFC Champions League", "afc.cup": "Asia · AFC Cup", "arg.3": "Argentina · Primera B", "arg.copa": "Argentina · Copa Argentina",
    "bra.copa_do_brazil": "Brazil · Copa do Brasil", "caf.champions": "Africa · CAF Champions League", "caf.confed": "Africa · CAF Confederation Cup",
    "conmebol.libertadores": "South America · Libertadores", "conmebol.sudamericana": "South America · Sudamericana",
    "eng.fa": "England · FA Cup", "eng.league_cup": "England · League Cup", "eng.trophy": "England · EFL Trophy", "esp.copa_del_rey": "Spain · Copa del Rey",
    "fra.coupe_de_france": "France · Coupe de France", "ger.dfb_pokal": "Germany · DFB-Pokal", "ita.coppa_italia": "Italy · Coppa Italia",
    "ned.cup": "Netherlands · KNVB Cup", "por.taca.portugal": "Portugal · Taça de Portugal", "sco.challenge": "Scotland · Challenge Cup",
    "sco.cis": "Scotland · League Cup", "uefa.champions": "Europe · Champions League", "uefa.europa": "Europe · Europa League",
    "uefa.europa.conf": "Europe · Conference League", "uefa.nations": "Europe · Nations League", "club.friendly": "World · Club friendlies",
    "fifa.friendly": "World · International friendlies"}
PREFIX = "EX:"
LIMIT = 1000                   # games asked for in one answer (January has 490 friendlies). A list this long goes on: what is missing from it is not off
FACT_COLS = ("shots_h", "shots_a", "sot_h", "sot_a", "c_h", "c_a", "yc_h", "yc_a", "rc_h", "rc_a", "f_h", "f_a", "hthg", "htag")


def league_label(code):
    slug = code[len(PREFIX):] if code.startswith(PREFIX) else code
    return LEAGUES.get(slug, slug)


def dec(american):
    """US-style price (+140, -170, EVEN) as a decimal price, or None."""
    if american is None:
        return None
    t = str(american).strip().upper()
    if t in ("EVEN", "EV", "PK"):
        return 2.0
    try:
        v = float(t)
    except ValueError:
        return None
    if v == 0:
        return None
    return 1 + v / 100 if v > 0 else 1 + 100 / -v


def _price(node):
    if not isinstance(node, dict):
        return None
    for k in ("close", "open"):
        p = dec((node.get(k) or {}).get("odds"))
        if p:
            return p
    return None


def _line(node):
    for k in ("close", "open"):
        t = str((node.get(k) or {}).get("line") or "") if isinstance(node, dict) else ""
        if t[:1] in "ou" and t[1:].replace(".", "", 1).isdigit():
            return float(t[1:])
    return None


def _over25_from(over_dec, under_dec, line):
    """Chance of 3+ goals from the over/under price on any x.5 line (total goals treated as Poisson). Returns (over, under) prices for 2.5 or None."""
    if not over_dec or not under_dec or line is None or line % 1 != 0.5:
        return None
    p = (1 / over_dec) / (1 / over_dec + 1 / under_dec)
    if line != 2.5:
        k = int(line) + 1
        try:
            mean = brentq(lambda m: 1 - sum(math.exp(-m) * m ** i / math.factorial(i) for i in range(k)) - p, 0.05, 12.0)
        except ValueError:
            return None
        p = 1 - sum(math.exp(-mean) * mean ** i / math.factorial(i) for i in range(3))
    if not 0.02 < p < 0.98:
        return None
    return 1 / p, 1 / (1 - p)


def _odds_of(comp):
    block = next((o for o in (comp.get("odds") or []) if isinstance(o, dict)), None)
    if not block:
        return None, None, None, None, None
    ml = block.get("moneyline") or {}
    h, d, a = _price(ml.get("home")), _price(ml.get("draw")), _price(ml.get("away"))
    if None in (h, d, a):
        h = d = a = None
    tot = block.get("total") or {}
    ou = _over25_from(_price(tot.get("over")), _price(tot.get("under")), _line(tot.get("over")))
    return h, d, a, (ou[0] if ou else None), (ou[1] if ou else None)


def _stat(side, name):
    for x in (side.get("statistics") or []):
        if x.get("name") == name:
            try:
                return int(float(x.get("displayValue")))
            except (TypeError, ValueError):
                return None
    return None


def match_facts(comp, sides, hg, ag):
    """What ESPN's scoreboard says about a finished game besides the score: shots, shots on target, corners, fouls, cards, and goals by 45'.
    Anything missing stays None. Goals by half are dropped if they do not add up to the final score."""
    out = {"shots_h": _stat(sides["home"], "totalShots"), "shots_a": _stat(sides["away"], "totalShots"),
           "sot_h": _stat(sides["home"], "shotsOnTarget"), "sot_a": _stat(sides["away"], "shotsOnTarget"),
           "c_h": _stat(sides["home"], "wonCorners"), "c_a": _stat(sides["away"], "wonCorners"),
           "f_h": _stat(sides["home"], "foulsCommitted"), "f_a": _stat(sides["away"], "foulsCommitted"),
           "yc_h": None, "yc_a": None, "rc_h": None, "rc_a": None, "hthg": None, "htag": None}
    if (out["sot_h"] or 0) + (out["sot_a"] or 0) == 0:   # ESPN fills 0 for leagues it keeps no shot stats for: that is "unknown", not "no shots"
        for k in ("shots_h", "shots_a", "sot_h", "sot_a", "c_h", "c_a", "f_h", "f_a"):
            out[k] = None
    details = comp.get("details")
    if not details:
        return out
    hid, aid = str(sides["home"]["team"].get("id")), str(sides["away"]["team"].get("id"))
    yc, rc, fh = {hid: 0, aid: 0}, {hid: 0, aid: 0}, {hid: 0, aid: 0}
    goals = {hid: 0, aid: 0}
    for d in details:
        tid = str((d.get("team") or {}).get("id"))
        if tid not in yc:
            continue
        if d.get("yellowCard"):
            yc[tid] += 1
        if d.get("redCard"):
            rc[tid] += 1
        if d.get("scoringPlay"):
            other = aid if tid == hid else hid
            who = other if d.get("ownGoal") else tid          # an own goal counts for the other side
            goals[who] += 1
            try:
                minute = int(str((d.get("clock") or {}).get("displayValue", "")).split("'")[0])
            except ValueError:
                minute = None
            if minute is not None and minute <= 45:
                fh[who] += 1
    out.update(yc_h=yc[hid], yc_a=yc[aid], rc_h=rc[hid], rc_a=rc[aid])
    if goals[hid] == hg and goals[aid] == ag and not any(d.get("shootout") for d in details):
        out.update(hthg=fh[hid], htag=fh[aid])
    return out


def season_of(e, league):
    """The table a game counts for: "2026" (the year the season began), with the stage where every stage has a table of its own: "2026 apertura", "2026 league-phase"."""
    s = e.get("season") or {}
    stage = str(s.get("slug") or "").split("---")[0]
    if not s.get("year") or league[len(PREFIX):] in FILES.values():      # football-data's files name the seasons of their own leagues
        return ""
    return f"{s['year']} {stage}" if stage and (is_cup(league) or stage in ("apertura", "clausura")) else str(s["year"])


def parse_events(events, league):
    """(played, fixtures) from ESPN scoreboard events. Games in play, postponed or cancelled are left out."""
    played, fixtures = [], []
    for e in events:
        try:
            comp = (e.get("competitions") or [{}])[0]
            sides = {x["homeAway"]: x for x in comp.get("competitors", [])}
            home, away = sides["home"]["team"]["displayName"], sides["away"]["team"]["displayName"]
            when = datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone()
        except (KeyError, TypeError, ValueError):
            continue
        st = (e.get("status") or {}).get("type") or {}
        if st.get("completed"):
            try:
                hg_, ag_ = int(sides["home"]["score"]), int(sides["away"]["score"])
                played.append(dict(date=when.date().isoformat(), league=league, season=season_of(e, league), home=home, away=away, hg=hg_, ag=ag_,
                                   **match_facts(comp, sides, hg_, ag_)))
            except (KeyError, TypeError, ValueError):
                pass
            continue
        if st.get("state") == "in" or any(w in str(st.get("name", "")).upper() for w in CALLED_OFF) or NOBODY in home + away:
            continue
        h, d, a, over, under = _odds_of(comp)
        fixtures.append(dict(date=when.date().isoformat(), time=when.strftime("%H:%M"), league=league, home=home, away=away,
                             odds_h=h, odds_d=d, odds_a=a, ou_over=over, ou_under=under))
    return played, fixtures


CALLED_OFF, NOBODY = ("POSTPONED", "CANCEL", "SUSPENDED", "ABANDON"), "TBD "            # "TBD Home", "TBD Away": a game nobody can bet on yet. It comes back with its opponent


def still_on(events, league):
    """(the games ESPN still has on, whatever their state; the pairs put off or called off): what a line of the list is checked against."""
    on, off = [], set()
    for e in events:
        try:
            sides = {x["homeAway"]: x["team"]["displayName"] for x in e["competitions"][0]["competitors"]}
            when = datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone()
            home, away = sides["home"], sides["away"]
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        if NOBODY in home + away or any(w in str(((e.get("status") or {}).get("type") or {}).get("name", "")).upper() for w in CALLED_OFF):
            off.add((home, away))
        else:
            on.append(dict(date=when.date().isoformat(), time=when.strftime("%H:%M"), league=league, home=home, away=away))
    return on, off - {(g["home"], g["away"]) for g in on}


def _months(today, back, forward=1):
    y, m = int(today[:4]), int(today[5:7])
    m -= back
    while m < 1:
        y, m = y - 1, m + 12
    out = []
    for _ in range(back + forward + 1):
        out.append(f"{y}{m:02d}")
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def run_espn_leagues(conn, fetch, today, months_back=9, leagues=None):
    """Download each league month by month (several at a time) and save. Returns (results added, fixtures added, status line, errors)."""
    leagues = leagues or [k for k in LEAGUES if k not in WHOLE]      # ESPN has no games for those five: they come from football-data's files
    jobs = [(slug, ym) for slug in leagues for ym in _months(today, months_back)]
    errs, got, whole, clubs = [], {}, {}, None

    def one(job):
        slug, ym = job
        try:
            return job, json.loads(fetch(f"{ESPN}/{slug}/scoreboard?dates={ym}&limit={LIMIT}", headers=UA)).get("events", []), None
        except Exception as err:
            return job, [], f"{slug} {ym}: {err}"
    with ThreadPoolExecutor(8) as pool:
        for job, events, err in pool.map(one, jobs):
            if err:
                errs.append(err)
            elif len(events) < LIMIT:
                whole.setdefault(job[0], set()).add(f"{job[1][:4]}-{job[1][4:]}")
            got.setdefault(job[0], []).extend(events)
    n_res = n_fx = 0
    with_odds = 0
    for slug, events in got.items():
        code = PREFIX + slug
        played, fixtures = parse_events(events, code)
        for r in played:
            n_res += conn.execute("INSERT OR IGNORE INTO matches (date, league, season, home, away, hg, ag) VALUES (?,?,?,?,?,?,?)",
                                  (r["date"], r["league"], r["season"], r["home"], r["away"], r["hg"], r["ag"])).rowcount
            if r["season"]:
                conn.execute("UPDATE matches SET season=? WHERE date=? AND home=? AND away=? AND COALESCE(season, '')=''", (r["season"], r["date"], r["home"], r["away"]))
            conn.execute("UPDATE matches SET " + ", ".join(f"{k}=COALESCE(?, {k})" for k in FACT_COLS) + " WHERE date=? AND home=? AND away=?",
                         [r.get(k) for k in FACT_COLS] + [r["date"], r["home"], r["away"]])
            conn.execute("DELETE FROM fixtures WHERE league=? AND home=? AND away=? AND ABS(julianday(date)-julianday(?))<=1",
                         (r["league"], r["home"], r["away"], r["date"]))
        for f in fixtures:
            new = conn.execute("INSERT OR IGNORE INTO fixtures (date, time, league, home, away, odds_h, odds_d, odds_a) VALUES (?,?,?,?,?,?,?,?)",
                                 (f["date"], f["time"], f["league"], f["home"], f["away"], f["odds_h"], f["odds_d"], f["odds_a"])).rowcount
            n_fx += new
            game = (f["date"], f["home"], f["away"])
            if not new and conn.execute("UPDATE fixtures SET time=?, league=? WHERE date=? AND home=? AND away=? AND (time IS NOT ? OR league<>?)", (f["time"], code, *game, f["time"], code)).rowcount:
                names.relabel(conn, *game)      # another kick-off time, or a cup tie an odds feed had put under the league both clubs play in
            if f["odds_h"]:
                with_odds += 1
                conn.execute("UPDATE fixtures SET odds_h=?, odds_d=?, odds_a=? WHERE date=? AND home=? AND away=?",
                             (f["odds_h"], f["odds_d"], f["odds_a"], f["date"], f["home"], f["away"]))
                conn.execute("DELETE FROM fixture_odds_src WHERE date=? AND home=? AND away=? AND src='propline'", (f["date"], f["home"], f["away"]))
                from scoresense import extlines
                extlines.record_odds(conn, "espn", f["date"], f["home"], f["away"], f["odds_h"], f["odds_d"], f["odds_a"])
            if f["ou_over"]:
                conn.execute("INSERT OR REPLACE INTO fixture_ou VALUES (?,?,?,?,?)", (f["date"], f["home"], f["away"], f["ou_over"], f["ou_under"]))
        on, off = still_on(events, code)
        clubs = onegame.trim(conn, code, on, off, whole.get(slug, set()) & {g["date"][:7] for g in on}, today, clubs)      # a month with nothing in it says nothing: ESPN answers so when it has trouble
    conn.commit()
    ok = sum(1 for s in got if got[s])
    return n_res, n_fx, f"{n_res} new results and {n_fx} new games from {ok} of {len(leagues)} leagues ({with_odds} with bookmaker prices)", errs

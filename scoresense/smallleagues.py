"""Prices for the smaller leagues. football-data.co.uk keeps one free file per country with every result since 2012 and its closing price, and a short list of coming
games with today's prices.

Ten of these leagues reach the app through ESPN, which gives scores and facts but no price, so the app model had to work there without its best input. On 6,739 unseen games
in 16 smaller leagues past prices closed 47% of its gap to the closing price. The other five (WHOLE) ESPN lists but sends no games for: they come in from the files alone.
Russia is left out: its file stopped in August 2026.

  - The two sources spell clubs differently ("RB Salzburg" is "Salzburg" there, "AGF" is "Aarhus"), so clubs are paired by the games both list, never by the look of a name.
  - A game that cannot be paired for certain is left out. A game is never added twice.
  - Only the end of a file is downloaded, and nothing at all when it has not changed (the files are up to 900 KB, and phone data costs money)."""
import csv
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from scoresense import kickoff
from scoresense.loader import _pick_odds

URL = "https://www.football-data.co.uk/new/{code}.csv"
NEXT_URL = "https://www.football-data.co.uk/new_league_fixtures.csv"
FILES = {"ARG": "arg.1", "AUT": "aut.1", "BRA": "bra.1", "CHN": "chn.1", "DNK": "den.1", "FIN": "fin.1", "IRL": "irl.1", "JPN": "jpn.1", "MEX": "mex.1",
         "NOR": "nor.1", "POL": "pol.1", "ROU": "rou.1", "SWE": "swe.1", "SWZ": "sui.1", "USA": "usa.1"}        # file -> ESPN's name for the league
COUNTRY = {"Argentina": "arg.1", "Austria": "aut.1", "Brazil": "bra.1", "China": "chn.1", "Denmark": "den.1", "Finland": "fin.1", "Ireland": "irl.1", "Japan": "jpn.1",
           "Mexico": "mex.1", "Norway": "nor.1", "Poland": "pol.1", "Romania": "rou.1", "Sweden": "swe.1", "Switzerland": "sui.1", "USA": "usa.1"}
WHOLE = {"fin.1", "irl.1", "pol.1", "rou.1", "sui.1"}
KEEP_DAYS = 600                  # 550 to 1,500 days of history forecast equally well (1.0180 to 1.0181 on 6,563 games), 300 a little worse (1.0186)
FULL, TAIL = 125_000, 15_000     # bytes from the end of a file: the whole window the first time, the newest hundred games or so after that
FRESH_DAYS = 20                  # a league not read for this long is read whole again
PAIRED, CLEAR = 3, 3             # a club is paired on at least this many shared games, and this many times more than any rival (real clubs: 8 to 31 against at most 2.2)
COLS = ("Country,League,Season,Date,Time,Home,Away,HG,AG,Res,PSCH,PSCD,PSCA,MaxCH,MaxCD,MaxCA,AvgCH,AvgCD,AvgCA,BFECH,BFECD,BFECA,B365CH,B365CD,B365CA").split(",")
# The average of the bookmakers, else bet365. Not Pinnacle: the site says its Pinnacle prices have been out of date since July 2025.
CLOSING = [("AvgC", ("AvgCH", "AvgCD", "AvgCA")), ("B365C", ("B365CH", "B365CD", "B365CA"))]
COMING = [("Avg", ("AvgH", "AvgD", "AvgA")), ("B365", ("B365H", "B365D", "B365A"))]
SCHEMA = "CREATE TABLE IF NOT EXISTS small_names (league TEXT, theirs TEXT, ours TEXT, UNIQUE(league, theirs));"


def _iso(text):
    return datetime.strptime(text.strip(), "%d/%m/%Y").date().isoformat()


def _near(day):
    d = date.fromisoformat(day)
    return [(d + timedelta(days=k)).isoformat() for k in (0, -1, 1)]


def parse(text):
    """(games, lines that made no sense) from a whole file or from only its end: then the first line is cut short and dropped, and the columns are the usual ones.
    A line counts only when its result letter agrees with its score, so a changed layout is noticed instead of saved."""
    lines = text.lstrip("\ufeff").splitlines()
    if not lines:
        return [], 0
    names = lines[0].split(",") if lines[0].startswith("Country,") else COLS
    out, bad = [], 0
    for v in csv.reader(lines[1:]):
        if not any(v):
            continue
        r = dict(zip(names, v))
        try:
            day, hg, ag, home, away = _iso(r["Date"]), int(r["HG"]), int(r["AG"]), r["Home"].strip(), r["Away"].strip()
            fine = home and away and r["Res"] == ("H" if hg > ag else "A" if hg < ag else "D")
        except (KeyError, ValueError):
            fine = False
        if not fine:
            bad += 1
            continue
        h, d, a, src = _pick_odds(r, CLOSING)
        out.append({"date": day, "league": r["League"].strip(), "season": r["Season"].strip(), "home": home, "away": away, "hg": hg, "ag": ag,
                    "odds": (h, d, a) if src else None, "src": src})
    return out, bad


def pair(ours, rows):
    """{their club: our club}, learned from games with the same score on the same day, give or take one (a late game can carry the next day's date on the phone).
    ours = (date, home, away, home goals, away goals)."""
    by = defaultdict(list)
    for day, h, a, x, y in ours:
        by[day, x, y].append((h, a))
    votes = Counter()
    for r in rows:
        hits = [g for day in _near(r["date"]) for g in by.get((day, r["hg"], r["ag"]), [])]
        for h, a in hits:
            votes[r["home"], h] += 1 / len(hits)
            votes[r["away"], a] += 1 / len(hits)
    out, used = {}, set()
    for (t, o), n in votes.most_common():
        if t in out or o in used:
            continue
        rival = max((m for (t2, o2), m in votes.items() if (t2 == t) != (o2 == o)), default=0)
        if n >= PAIRED and n >= CLEAR * rival:
            out[t] = o
            used.add(o)
    return out


def _known(conn, slug):
    return {r[0]: r[1] for r in conn.execute("SELECT theirs, ours FROM small_names WHERE league=?", (slug,))}


def _setting(conn, key):
    r = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r[0] if r else None


def _save(conn, key, value):
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, value))


def _drop_doubles(conn, code):
    """The same game listed on two neighbouring days (each source dates a late game its own way): one stays, with whatever price either had."""
    for a, b in conn.execute("SELECT a.rowid, b.rowid FROM matches a JOIN matches b ON b.home=a.home AND b.away=a.away AND b.date=date(a.date, '+1 day') "
                             "WHERE a.league=? AND b.league=?", (code, code)).fetchall():
        ra, rb = (conn.execute("SELECT yc_h, odds_h, odds_d, odds_a, odds_src, season FROM matches WHERE rowid=?", (i,)).fetchone() for i in (a, b))
        if not ra or not rb:
            continue
        keep, drop, other = (a, b, rb) if ra["yc_h"] is not None or rb["yc_h"] is None else (b, a, ra)      # ESPN's row carries the cards and shots
        conn.execute("DELETE FROM matches WHERE rowid=?", (drop,))
        conn.execute("UPDATE matches SET odds_h=COALESCE(odds_h, ?), odds_d=COALESCE(odds_d, ?), odds_a=COALESCE(odds_a, ?), odds_src=COALESCE(odds_src, ?), "
                     "season=CASE WHEN COALESCE(season, '')='' THEN ? ELSE season END WHERE rowid=?", (*tuple(other)[1:], keep))


def join(conn, slug, rows, today):
    """Puts one file's games beside the app's own. Returns (priced, added, left out), or None when ESPN has not sent this league yet."""
    code = "EX:" + slug
    cut = (date.fromisoformat(today) - timedelta(days=KEEP_DAYS)).isoformat()
    rows = sorted((r for r in rows if r["date"] >= cut and "Challenge" not in r["league"]), key=lambda r: r["date"])      # Switzerland's file has held its second division too
    since = None
    if slug not in WHOLE:
        since = _setting(conn, f"small_since_{slug}")      # the first day of ESPN's own list: before it every game comes from the file
        if not since:
            since = conn.execute("SELECT MIN(date) FROM matches WHERE league=?", (code,)).fetchone()[0]
            if not since:
                return None
            _save(conn, f"small_since_{slug}", since)
    known, games = {}, defaultdict(list)
    if since:
        ours = conn.execute("SELECT rowid AS id, date, home, away, hg, ag FROM matches WHERE league=? AND date>=? AND hg IS NOT NULL", (code, since)).fetchall()
        known = {**_known(conn, slug), **pair([tuple(r)[1:] for r in ours], rows)}
        for g in ours:
            for club in (g["home"], g["away"]):
                games[club].append(g)

    def find(r):
        """Our row for this game. Nobody plays twice in three days, so one club known for certain is enough, and it tells us who the other is."""
        h, a, days = known.get(r["home"]), known.get(r["away"]), _near(r["date"])
        for side, club, rest, other in (("home", h, "away", a), ("away", a, "home", h)):
            for g in games.get(club, []) if club else []:
                if g[side] != club or g["date"] not in days:
                    continue
                if other is None and g[rest] not in known.values():
                    known[r[rest]] = g[rest]
                    return g
                if g[rest] == other:
                    return g
        return None

    def busy(club, days):
        return any(g["date"] in days for g in games.get(club, []))

    before = _known(conn, slug)
    priced = added = left = 0
    todo = []
    for r in rows:
        g = find(r) if since and r["date"] >= _near(since)[1] else None
        if g:
            if r["odds"]:
                priced += conn.execute("UPDATE matches SET odds_h=?, odds_d=?, odds_a=?, odds_src=? WHERE rowid=?", (*r["odds"], r["src"], g["id"])).rowcount
            conn.execute("UPDATE matches SET season=? WHERE rowid=?", (r["season"], g["id"]))
        elif since and r["date"] >= since and (not {r["home"], r["away"]} <= set(known) or busy(known[r["home"]], _near(r["date"])) or busy(known[r["away"]], _near(r["date"]))):
            left += 1                       # one of the clubs is still a stranger, or ESPN has it playing somebody else: adding this could list the game twice
        else:
            todo.append(r)
    for t, o in known.items():
        if before.get(t) != o:
            conn.execute("INSERT OR REPLACE INTO small_names (league, theirs, ours) VALUES (?,?,?)", (slug, t, o))
            if t != o:                      # games saved under the file's spelling while the club was unknown go over to the app's
                conn.execute("UPDATE OR IGNORE matches SET home=? WHERE league=? AND home=?", (o, code, t))
                conn.execute("UPDATE OR IGNORE matches SET away=? WHERE league=? AND away=?", (o, code, t))
    for r in todo:
        h, a = known.get(r["home"], r["home"]), known.get(r["away"], r["away"])
        o = r["odds"] or (None, None, None)
        new = conn.execute("INSERT OR IGNORE INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                           (r["date"], code, r["season"], h, a, r["hg"], r["ag"], *o, r["src"])).rowcount
        added += new
        if not new and r["odds"]:
            conn.execute("UPDATE matches SET odds_h=?, odds_d=?, odds_a=?, odds_src=?, season=? WHERE date=? AND home=? AND away=? AND league=?",
                         (*o, r["src"], r["season"], r["date"], h, a, code))
    if rows:                                # results newer than the file belong to the season it ends in
        conn.execute("UPDATE matches SET season=? WHERE league=? AND COALESCE(season, '')='' AND date>=?", (rows[-1]["season"], code, _near(rows[-1]["date"])[1]))
    _drop_doubles(conn, code)
    return priced, added, left


def _http_date(iso):
    d = datetime.fromisoformat(iso) - timedelta(hours=1)      # an hour of slack for a phone clock that runs fast
    return f"{('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')[d.weekday()]}, {d.day:02d} {('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')[d.month - 1]} {d:%Y %H:%M:%S} GMT"


def _read(fetch, code, state):
    """(games, bad lines) of one file, or None when it has not changed since the last read."""
    def ask(size, since=None):
        return fetch(URL.format(code=code), headers={"Range": f"bytes=-{size}", **({"If-Modified-Since": since} if since else {})})
    if not state:
        return parse(ask(FULL))
    text = ask(TAIL, _http_date(state["at"]))
    if not text.strip():
        return None
    rows, bad = parse(text)
    return (rows, bad) if rows and rows[0]["date"] <= state["last"] else parse(ask(FULL))      # the end of the file must reach back to the last game saved


def _coming(conn, text, today):
    """The coming games of these leagues with today's average and best prices. Returns how many got a price."""
    from scoresense import extlines, names, propline
    n = 0
    for r in csv.DictReader(text.lstrip("\ufeff").splitlines()):
        slug = COUNTRY.get((r.get("Country") or "").strip())
        try:
            day = _iso(r.get("Date") or "")
        except ValueError:
            continue
        h, d, a, src = _pick_odds(r, COMING)
        if not slug or day < today or not src or "Challenge" in (r.get("League") or ""):
            continue
        code, known = "EX:" + slug, _known(conn, slug)
        home, away = ((r.get(k) or "").strip() for k in ("Home", "Away"))
        if slug not in WHOLE:
            home, away = known.get(home), known.get(away)
        if not home or not away:
            continue
        near = tuple(_near(day))
        fx = conn.execute("SELECT date FROM fixtures WHERE league=? AND home=? AND away=? AND date IN (?,?,?)", (code, home, away, *near)).fetchone()
        if fx:
            day = fx[0]
        else:
            conn.execute("INSERT OR IGNORE INTO fixtures (date, time, league, home, away) VALUES (?,?,?,?,?)", (day, kickoff.to_phone(day, r.get("Time"), "uk"), code, home, away))
        conn.execute("UPDATE fixtures SET odds_h=?, odds_d=?, odds_a=? WHERE date=? AND home=? AND away=?", (h, d, a, day, home, away))
        conn.execute("INSERT OR REPLACE INTO fixture_odds_src VALUES (?,?,?,?)", (day, home, away, "football-data"))
        extlines.record_odds(conn, "football-data", day, home, away, h, d, a)
        top, _, _, _ = best = _pick_odds(r, [("Max", ("MaxH", "MaxD", "MaxA"))])
        if top:
            propline.save_best(conn, day, home, away, {k: (p, "") for k, p in zip("hda", best)})
        for f in conn.execute("SELECT rowid AS id, home, away FROM fixtures WHERE date IN (?,?,?) AND (league LIKE 'VB:%' OR league LIKE 'OA:%')", near).fetchall():
            if names.same_game(home, away, f["home"], f["away"]):
                conn.execute("DELETE FROM fixtures WHERE rowid=?", (f["id"],))      # the same game under another site's spelling
        n += 1
    return n


def run(conn, fetch, today):
    """Reads the files that have changed and joins them to the app's games. Returns (games added, status, errors)."""
    conn.executescript(SCHEMA)
    now = datetime.now(timezone.utc)
    states, errs = {}, []
    for code in FILES:
        s = json.loads(_setting(conn, f"small_{code}") or "null")
        states[code] = s if s and (now - datetime.fromisoformat(s["at"])).days < FRESH_DAYS else None

    def one(code):
        try:
            return code, _read(fetch, code, states[code]), None
        except Exception as err:
            return code, None, f"{code}: {err}"
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(one, FILES))
    priced = added = left = changed = 0
    for code, answer, err in got:
        if err:
            errs.append(err)
        if not answer:
            continue
        rows, bad = answer
        if bad > 4 and bad > 0.2 * (len(rows) + bad):
            errs.append(f"{code}: the file's layout has changed, nothing saved from it")
            continue
        res = join(conn, FILES[code], rows, today) if rows else None
        if res is None:                     # nothing in it, or ESPN's list is not in yet: asked again next time
            continue
        priced, added, left, changed = priced + res[0], added + res[1], left + res[2], changed + 1
        _save(conn, f"small_{code}", json.dumps({"at": now.replace(tzinfo=None).isoformat(timespec="seconds") + "+00:00", "last": max(r["date"] for r in rows)}))
        conn.commit()
    try:
        coming = _coming(conn, fetch(NEXT_URL), today)
    except Exception as err:
        coming = 0
        errs.append(f"coming games: {err}")
    conn.commit()
    status = f"{changed} of {len(FILES)} files had news: {priced} games priced, {added} added" + (f", {left} not matched" if left else "") + f" · {coming} coming games with prices"
    return added, status, errs


def probe(fetch):
    """One small read for the Test button. Saves nothing."""
    rows, _ = parse(fetch(URL.format(code="SWE"), headers={"Range": "bytes=-3000"}))
    return f"OK: the files answer (Sweden's last game: {rows[-1]['date']}). {len(FILES)} leagues are read when you press Refresh" if rows else "failed: the file came back empty"

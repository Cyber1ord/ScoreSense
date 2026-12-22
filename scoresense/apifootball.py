"""API-Football (api-sports.io, free key, 100 requests a day): who is injured or suspended, and who actually started, saved every day as history.

What is saved (nothing is thrown away, so it can be graded later):
  af_fixtures  each game it lists for yesterday, today and tomorrow that matches a game the app already has, under the app's own team names
  af_injuries  the injury list as it stood on the day it was read (snapshot), 'Missing Fixture' = out, 'Questionable' = doubtful
  af_lineups   the starting eleven of each team once published (kept for finished games too)
How it is used:
  - a missing player counts as a KEY player only when he started most of his team's last saved games (needs 3 saved lineups for the team);
    the count feeds the risk rating. It never moves a chance
  - two signals are logged BEFORE kick-off in sig_log: af_out_diff (away minus home players out) and af_rot_diff (away minus home starters
    changed since the previous saved game). They are candidate signals for My model in residual.py: each is tested on its own against the market
    (walk-forward) and admitted only when it has proven a gain. They only ever reach My model's chances; the market line itself stays untouched."""
import datetime as dt
import json
import re
from urllib.parse import urlencode

from scoresense import kickoff, names, residual

BASE = "https://v3.football.api-sports.io"
BUDGET = 90                  # the free plan allows 100 a day: keep a few for the Test button
RESERVE = 3
KEY_MIN_LINEUPS = 3          # saved lineups a team needs before we say who its regular starters are
KEY_SHARE = 0.5              # a player is a regular when he started at least this share of the team's last LAST games
LAST = 6
OUT = "Missing Fixture"
NOT_STARTED = ("NS", "TBD")
GONE = ("PST", "CANC", "ABD", "AWD", "WO", "SUSP")
RAPID = "https://api-football-v1.p.rapidapi.com/v3"      # the same data for people who signed up through RapidAPI: another address and other headers
WHERE = ("Sign in at dashboard.api-football.com, open Account, then My Access. The key is the blurred text at the top right: it shows when a mouse is over it, "
         "so on a phone use the browser's 'Desktop site' and tap it, or copy it on a computer. The confirmation email must be opened first.")

SCHEMA = """
CREATE TABLE IF NOT EXISTS af_fixtures (
    fid INTEGER PRIMARY KEY, day TEXT, kickoff TEXT, league TEXT, home TEXT, away TEXT, home_id INTEGER, away_id INTEGER,
    app_date TEXT, app_home TEXT, app_away TEXT, status TEXT, fetched TEXT
);
CREATE TABLE IF NOT EXISTS af_injuries (
    snap TEXT, fid INTEGER, team_id INTEGER, team TEXT, player_id INTEGER, player TEXT, kind TEXT, reason TEXT,
    UNIQUE(snap, fid, player_id)
);
CREATE TABLE IF NOT EXISTS af_lineups (
    fid INTEGER, team_id INTEGER, team TEXT, kickoff TEXT, formation TEXT, start_ids TEXT, start_names TEXT, fetched TEXT,
    UNIQUE(fid, team_id)
);
CREATE TABLE IF NOT EXISTS af_snaps (snap TEXT, asked TEXT, UNIQUE(snap, asked));
CREATE TABLE IF NOT EXISTS af_calls (day TEXT PRIMARY KEY, n INTEGER);
CREATE TABLE IF NOT EXISTS af_tried (fid INTEGER PRIMARY KEY, n INTEGER);
"""


class QuotaUsed(Exception):
    """The day's allowance (ours or the provider's) is used up."""


class NoAccess(Exception):
    """The free plan does not reach what was asked (a date outside its window, for example)."""


def ensure(conn):
    conn.executescript(SCHEMA)


def clean_key(text):
    """A pasted key without the spaces, quotes, line breaks or 'x-apisports-key:' label that came along with it."""
    k = re.sub(r"[^0-9A-Za-z]", "", re.sub(r"(?i)x-(apisports|rapidapi)-key", "", text or ""))
    return k.lower() if re.fullmatch(r"[0-9A-Fa-f]{32}", k) else k          # typed by hand, a phone keyboard makes the first letter a capital


def from_rapid(key):
    return bool(re.search(r"msh.+jsn", key or ""))


def shape(key):
    """What is odd about this key, in plain words, without showing it; '' when it looks like a normal one."""
    if from_rapid(key) or re.fullmatch(r"[0-9a-f]{32}", key or ""):
        return ""
    n = len(key or "")
    return (f"What was saved has {n} characters; an API-Football key normally has 32, only 0-9 and a-f" if n != 32
            else "What was saved has 32 characters but holds letters after f, which an API-Football key normally does not")


def key_from(conn):
    from scoresense.sources import get_setting
    return clean_key(get_setting(conn, "apifootball_key"))


def _head(key):
    """Only the header the provider documents: its guide warns against sending any other."""
    return {"x-rapidapi-key": key, "x-rapidapi-host": "api-football-v1.p.rapidapi.com"} if from_rapid(key) else {"x-apisports-key": key}


def _base(key):
    return RAPID if from_rapid(key) else BASE


def refused(key):
    odd = shape(key)
    return "API-Football does not know this key. " + (odd + ", so something else was copied. " if odd else "It has the right look, so it is mistyped, replaced by a newer one, or not active yet. ") + WHERE


def _words(errs, key=""):
    """The provider's error in plain words."""
    text = "; ".join(f"{k}: {v}" for k, v in errs.items()) if isinstance(errs, dict) else "; ".join(str(x) for x in errs)
    return refused(key) if "application key" in text.lower() else text


def _net_words(err, key):
    """A failed connection in plain words, never showing the key."""
    text = str(err).replace(key, "***") if key else str(err)
    if from_rapid(key) and ("403" in text or "401" in text):
        return "This is a RapidAPI key, and RapidAPI says it has no API-Football plan. Subscribe to API-Football's free plan there, or use a key from dashboard.api-football.com."
    return text


def used_today(conn, today):
    r = conn.execute("SELECT n FROM af_calls WHERE day=?", (today,)).fetchone()
    return r[0] if r else 0


def _get(conn, fetch, key, today, path, **params):
    """One request, counted. Returns the 'response' list. Raises QuotaUsed, NoAccess or ValueError with the provider's own words."""
    if used_today(conn, today) >= BUDGET:
        raise QuotaUsed("the app's daily budget for API-Football is used")
    url = f"{_base(key)}/{path}" + ("?" + urlencode(params) if params else "")
    body = fetch(url, headers=_head(key))
    conn.execute("INSERT OR IGNORE INTO af_calls VALUES (?,0)", (today,))
    conn.execute("UPDATE af_calls SET n=n+1 WHERE day=?", (today,))
    d = json.loads(body)
    errs = d.get("errors")
    if errs:
        text = _words(errs, key)
        low = text.lower()
        if "do not have access" in low or "not have access" in low:
            raise NoAccess(text)
        if "request limit" in low or "rate limit" in low or "too many" in low:
            raise QuotaUsed(text)
        raise ValueError(text)
    return d.get("response") or []


def _day(iso):
    return str(iso)[:10]


def _kick(iso):
    try:
        return dt.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None


def _app_game(conn, day, home, away):
    """The app's own listing of this game (date, home, away) or None. Looks one day either side because kick-off dates differ by time zone."""
    from scoresense.loader import canonical      # the app's alias list first (Manchester United -> Man United), then the looser look-alike match
    ch, ca = canonical(conn, home), canonical(conn, away)
    for tbl in ("fixtures", "matches"):
        for r in conn.execute(f"SELECT date, home, away FROM {tbl} WHERE ABS(julianday(date)-julianday(?))<=1", (day,)).fetchall():
            if (ch, ca) == (r["home"], r["away"]) or names.same_game(ch, ca, r["home"], r["away"]) or names.same_game(home, away, r["home"], r["away"]):
                return r["date"], r["home"], r["away"]
    return None


def save_fixtures(conn, items, today):
    """Keep the games that match an app game. Returns (saved, not matched)."""
    saved = miss = 0
    for it in items:
        fx, lg, tm = it.get("fixture") or {}, it.get("league") or {}, it.get("teams") or {}
        h, a = (tm.get("home") or {}), (tm.get("away") or {})
        if not (fx.get("id") and h.get("name") and a.get("name")):
            continue
        status = ((fx.get("status") or {}).get("short")) or ""
        app = _app_game(conn, _day(fx.get("date")), h["name"], a["name"])
        if not app or status in GONE:
            miss += 1
            continue
        conn.execute("INSERT OR REPLACE INTO af_fixtures VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (fx["id"], _day(fx.get("date")), fx.get("date"), lg.get("name") or "", h["name"], a["name"], h.get("id"), a.get("id"),
                      app[0], app[1], app[2], status, today))
        saved += 1
    return saved, miss


def save_injuries(conn, items, today, now=None):
    """One snapshot per day: who was listed as out or doubtful as of `today`. Returns rows saved (games we do not track are skipped).
    With `now`, a game that has already kicked off is skipped, so every saved list was a pre-match list."""
    known = {r[0] for r in conn.execute("SELECT fid FROM af_fixtures")}
    if now is not None:
        late = set()
        for r in conn.execute("SELECT fid, kickoff FROM af_fixtures"):
            k = _kick(r["kickoff"])
            if k and (k if k.tzinfo else k.replace(tzinfo=dt.timezone.utc)) <= now:
                late.add(r["fid"])
        known -= late
    n = 0
    for it in items:
        p, t, fx = it.get("player") or {}, it.get("team") or {}, it.get("fixture") or {}
        if fx.get("id") not in known or not p.get("name"):
            continue
        conn.execute("INSERT OR REPLACE INTO af_injuries VALUES (?,?,?,?,?,?,?,?)",
                     (today, fx["id"], t.get("id"), t.get("name") or "", p.get("id") or hash(p["name"]) % 10 ** 9, p["name"],
                      p.get("type") or "", (p.get("reason") or "")[:60]))
        n += 1
    return n


def save_lineups(conn, fid, items, today):
    """Both teams' starting elevens for one game. Returns teams saved."""
    fx = conn.execute("SELECT kickoff FROM af_fixtures WHERE fid=?", (fid,)).fetchone()
    n = 0
    for it in items:
        t = it.get("team") or {}
        xi = [(x.get("player") or {}) for x in (it.get("startXI") or [])]
        xi = [p for p in xi if p.get("id")]
        if not t.get("id") or len(xi) < 9:
            continue
        conn.execute("INSERT OR REPLACE INTO af_lineups VALUES (?,?,?,?,?,?,?,?)",
                     (fid, t["id"], t.get("name") or "", fx["kickoff"] if fx else None, it.get("formation") or "",
                      json.dumps([p["id"] for p in xi]), json.dumps([p.get("name") or "" for p in xi]), today))
        n += 1
    return n


# ---- using what was saved ----

def regulars(conn, team_id, before=None):
    """Player ids who started at least KEY_SHARE of the team's last LAST saved games before `before` (a kick-off timestamp), or None while the
    team has fewer than KEY_MIN_LINEUPS saved lineups."""
    rows = conn.execute("SELECT start_ids FROM af_lineups WHERE team_id=? AND (? IS NULL OR kickoff<?) ORDER BY kickoff DESC LIMIT ?",
                        (team_id, before, before, LAST)).fetchall()
    if len(rows) < KEY_MIN_LINEUPS:
        return None
    count = {}
    for r in rows:
        for pid in json.loads(r["start_ids"]):
            count[pid] = count.get(pid, 0) + 1
    return {pid for pid, c in count.items() if c / len(rows) >= KEY_SHARE}


def _out_list(conn, fx, team_id, day):
    """(snapshot day, players listed as out for this team) as of the latest snapshot of that date taken on or before `day`, so a replay never sees later
    news. A game with nobody listed counts as 'none out' only when the provider listed injuries for other games of the same competition in that snapshot
    (otherwise it simply is not covered, and the answer is None)."""
    snap = conn.execute("SELECT MAX(snap) FROM af_snaps WHERE asked=? AND snap<=?", (fx["day"], day)).fetchone()[0]
    if not snap:
        return None, []
    covered = conn.execute("SELECT 1 FROM af_injuries i JOIN af_fixtures f ON f.fid=i.fid WHERE i.snap=? AND f.day=? AND f.league=? LIMIT 1",
                           (snap, fx["day"], fx["league"])).fetchone()
    if not covered:
        return None, []
    rows = conn.execute("SELECT player_id, player, kind, reason FROM af_injuries WHERE snap=? AND fid=? AND team_id=?", (snap, fx["fid"], team_id)).fetchall()
    return snap, [r for r in rows if r["kind"] == OUT]


def _side(conn, fx, team_id, day):
    snap, out = _out_list(conn, fx, team_id, day)
    if snap is None:
        return None
    reg = regulars(conn, team_id, fx["kickoff"])
    key = sum(1 for r in out if reg and r["player_id"] in reg)
    return {"names": [f"{r['player']} ({r['reason'] or 'out'})"[:60] for r in out][:6], "out": len(out), "key": key, "known": reg is not None}


def news_for_fixture(conn, fx, day=None):
    """The team-news dict shape the fixture rows use, built from the saved lists, or None when no snapshot exists for the game."""
    day = day or fx["app_date"]
    h = _side(conn, fx, fx["home_id"], day)
    a = _side(conn, fx, fx["away_id"], day)
    if h is None or a is None:
        return None
    if not (h["names"] or a["names"]):
        return None
    unknown = not (h["known"] and a["known"])
    note = (f"API-Football: {h['out']} out at home, {a['out']} away"
            + (" (starter history still building, so none counted as key yet)" if unknown else f"; {h['key']} and {a['key']} are regular starters"))
    return {"home_out": h["names"], "away_out": a["names"], "home_n": h["key"], "away_n": a["key"], "note": note, "source": "API-Football"}


def news_for(conn, day, home, away):
    try:
        fx = conn.execute("SELECT * FROM af_fixtures WHERE app_home=? AND app_away=? AND ABS(julianday(app_date)-julianday(?))<=1", (home, away, day)).fetchone()
    except Exception:
        return None
    return news_for_fixture(conn, fx, day) if fx else None


def news_table(conn):
    """(day, home, away) -> (home key players out, away key players out) for every saved game, replayed as of the game's own day (the Model test uses this)."""
    out = {}
    try:
        for fx in conn.execute("SELECT * FROM af_fixtures").fetchall():
            n = news_for_fixture(conn, fx)
            if n:
                out[(fx["app_date"], fx["app_home"], fx["app_away"])] = (n["home_n"], n["away_n"])
    except Exception:
        pass
    return out


def rotation(conn, fid, team_id, kick):
    """Starters in this lineup who were not in the team's previous saved lineup (0 to 11), or None without a previous one."""
    cur = conn.execute("SELECT start_ids FROM af_lineups WHERE fid=? AND team_id=?", (fid, team_id)).fetchone()
    prev = conn.execute("SELECT start_ids FROM af_lineups WHERE team_id=? AND kickoff<? ORDER BY kickoff DESC LIMIT 1", (team_id, kick)).fetchone()
    if not cur or not prev:
        return None
    return len(set(json.loads(cur["start_ids"])) - set(json.loads(prev["start_ids"])))


def log_signals(conn, now):
    """Log the two calibration signals for games that have NOT kicked off yet (so the value is what was knowable beforehand)."""
    n = 0
    stamp = now.isoformat()
    for fx in conn.execute("SELECT * FROM af_fixtures WHERE kickoff>? ", (stamp,)).fetchall():
        day = fx["app_date"]
        h = _side(conn, fx, fx["home_id"], day)
        a = _side(conn, fx, fx["away_id"], day)
        if h is not None and a is not None:
            residual.log_signal(conn, day, fx["app_home"], fx["app_away"], "af_out_diff", a["out"] - h["out"])
            n += 1
        rh, ra = rotation(conn, fx["fid"], fx["home_id"], fx["kickoff"]), rotation(conn, fx["fid"], fx["away_id"], fx["kickoff"])
        if rh is not None and ra is not None:
            residual.log_signal(conn, day, fx["app_home"], fx["app_away"], "af_rot_diff", ra - rh)
    return n


# ---- the daily run ----

def _wants_lineup(fx, now):
    """Finished or running games always; games about to start only in the last 90 minutes (lineups come out around an hour before)."""
    if fx["status"] in GONE:
        return False
    k = _kick(fx["kickoff"])
    if fx["status"] not in NOT_STARTED:
        return True
    return bool(k and now >= k - dt.timedelta(minutes=90))


def run(conn, fetch, today, key, now=None):
    """Read yesterday's, today's and tomorrow's games, the injury lists for today and tomorrow, and the starting elevens that are out.
    Returns (rows saved, status, errors)."""
    ensure(conn)
    if not key:
        return 0, "needs a free API-Football key (Settings)", []
    now = now or dt.datetime.now(dt.timezone.utc)
    d0 = dt.date.fromisoformat(today)
    errs, games, inj, lin, notes = [], 0, 0, 0, []

    def call(path, **p):
        return _get(conn, fetch, key, today, path, **p)

    try:
        days = [d0 - dt.timedelta(days=1), d0, d0 + dt.timedelta(days=1)]
        for d in days:
            try:
                s, m = save_fixtures(conn, call("fixtures", date=d.isoformat()), today)
                games += s
            except NoAccess as e:
                notes.append(f"the free plan does not reach {d}: {str(e)[:110]}")
        for d in days[1:]:
            try:
                inj += save_injuries(conn, call("injuries", date=d.isoformat()), today, kickoff.aware(now))
                conn.execute("INSERT OR IGNORE INTO af_snaps VALUES (?,?)", (today, d.isoformat()))
            except NoAccess as e:
                notes.append(f"injuries for {d}: {str(e)[:110]}")
        todo = [fx for fx in conn.execute("SELECT * FROM af_fixtures WHERE day>=? AND day<=? ORDER BY kickoff", (days[0].isoformat(), days[1].isoformat())).fetchall()
                if _wants_lineup(fx, now)
                and not conn.execute("SELECT 1 FROM af_lineups WHERE fid=?", (fx["fid"],)).fetchone()
                and (conn.execute("SELECT n FROM af_tried WHERE fid=?", (fx["fid"],)).fetchone() or (0,))[0] < 3]
        for fx in todo:
            if used_today(conn, today) >= BUDGET - RESERVE:
                notes.append("daily budget reached before every lineup was read; the rest come next time")
                break
            got = save_lineups(conn, fx["fid"], call("fixtures/lineups", fixture=fx["fid"]), today)
            lin += got
            if not got:      # not published (or not covered): try again on a later run, a few times at most
                conn.execute("INSERT OR IGNORE INTO af_tried VALUES (?,0)", (fx["fid"],))
                conn.execute("UPDATE af_tried SET n=n+1 WHERE fid=?", (fx["fid"],))
    except QuotaUsed as e:
        notes.append(f"stopped: {str(e)[:110]}")
    except Exception as e:
        errs.append(_net_words(e, key)[:480])
    logged = 0
    try:
        logged = log_signals(conn, now)
    except Exception as e:
        errs.append(f"signals: {e}")
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM af_lineups").fetchone()[0]
    inj_total = conn.execute("SELECT COUNT(*) FROM af_injuries").fetchone()[0]
    blocked = games == 0 and any("free plan" in n for n in notes)
    status = ("blocked by the free plan: " if blocked else "") + (f"{games} games matched, {inj} injury rows and {lin} lineups saved today (history: {inj_total} injury rows, {total} lineups; "
              f"{used_today(conn, today)}/{BUDGET} requests used today)" + ("; " + "; ".join(notes) if notes else ""))
    return games + inj + lin, status, errs[:3]


def probe(conn, fetch, key, today):
    """Test button: the account's plan and today's usage (the /status call is not counted against the daily allowance by the provider)."""
    if not key:
        return "needs a free API-Football key (Settings)"
    try:
        if from_rapid(key):         # RapidAPI has no account page: ask for something small instead
            d = json.loads(fetch(f"{RAPID}/timezone", headers=_head(key)))
            return "failed: " + _words(d["errors"], key) if d.get("errors") else "OK: RapidAPI key accepted. Injuries and lineups are saved when you press Refresh"
        d = json.loads(fetch(f"{BASE}/status", headers=_head(key)))
    except Exception as e:
        return "failed: " + _net_words(e, key)[:300]
    errs = d.get("errors")
    if errs:
        return "failed: " + _words(errs, key)
    r = d.get("response") or {}
    if isinstance(r, list):
        r = r[0] if r else {}
    req, sub = r.get("requests") or {}, r.get("subscription") or {}
    return f"OK: plan {sub.get('plan', '?')}, {req.get('current', '?')} of {req.get('limit_day', '?')} requests used today. Injuries and lineups are saved when you press Refresh"

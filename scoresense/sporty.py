"""SportyBet prices: the ones that pay more than they should.

The model does not beat the market, and nothing tested so far does. One bookmaker's single prices are another matter: on past games (four bookmakers, 2022 to 2025) a price at
least 1% above Pinnacle's fair price returned 106 for every 100 staked (6,285 picks), against 93 for all prices. The gain has shrunk (112, 106, 102 by season) and SportyBet was
not one of the four, so nothing here is proven for SportyBet. That is what the record on the page is for.

dino.markets (free key, 2,500 checks a month, one check per game returned) gives SportyBet Nigeria's win, draw and lose prices beside Pinnacle's and Betfair Exchange's.
  - Only today's games that have not started are asked for, league by league, all three bookmakers in one question.
  - The fair price is Pinnacle's with its cut taken out; Betfair Exchange's when Pinnacle has none and people are really trading there.
  - The first listing of a game is saved with its price and never changed. Final scores come from the same feed (free) or from the app's own results.
  - An app game without any price gets the sharp one, and it is kept as a price source of its own, so the app model can read it later as a past price."""
import json
import math
import re
import time
from datetime import datetime, timedelta, timezone
from html import escape
from urllib.parse import urlencode

from scoresense import extlines, kickoff, names
from scoresense.sources import get_setting, set_setting

BASE = "https://api.dino.markets/v2"
SITE = "https://dino.markets/signup/"
KEY = "sporty_key"
SPORTY, PINNACLE, EXCHANGE = "sportybet_ng", "pinnacle", "betfair_ex"
SOURCE = "sharp price"                 # the name its fair price is kept under among the app's other price sources
MONTHLY, RESERVE = 2500, 20          # free checks a month, and the few kept back for the Test button
MIN_OVER, MAX_OVER = 0.01, 0.15      # listed when SportyBet pays this much more than fair; further off is a mistake or another game
MAX_PRICE = 6.0                      # longer prices were too few in the past test to say anything
TIGHT = (0.985, 1.03)                # an exchange whose three prices add up outside this has nobody trading on it yet
SWEEP_DAYS = 14                      # leagues where SportyBet had no price are asked about again this seldom
PAUSE = 0.65                         # seconds between questions: the feed allows 100 a minute
GRADE_AFTER, GIVE_UP = timedelta(hours=2, minutes=30), timedelta(days=10)
JUDGE = 100
BIG = ("epl", "premier league - england", "la liga", "laliga", "italy serie a", "serie a", "bundesliga", "ligue", "efl champ", "championship")      # tried first by the Test button
NOT_90 = ("extra", "overtime", "pen", "shoot", "walk", "retire", "award", "abandon")      # ways a game ends whose score is not the 90-minute result
OTHER_TEAMS = ("women", "wsl", "nwsl", "femen", "frauen", "u17", "u18", "u19", "u20", "u21", "u23", "youth", "reserve", "_w_", "esoccer", "efootball")
SCHEMA = """
CREATE TABLE IF NOT EXISTS sporty_picks (
    eid TEXT PRIMARY KEY, day TEXT, start TEXT, league TEXT, home TEXT, away TEXT, sel TEXT, price REAL, fair_p REAL, sharp TEXT, made_at TEXT,
    now_price REAL, now_fair REAL, seen_at TEXT, hg INTEGER, ag INTEGER, void INTEGER DEFAULT 0, final_p REAL
);
CREATE TABLE IF NOT EXISTS sporty_leagues (league TEXT PRIMARY KEY, name TEXT, has INTEGER DEFAULT 0, asked TEXT);
"""


def ensure(conn):
    conn.executescript(SCHEMA)


# ------------------------------------------------------------------------------------------------------------------------ the feed
class Refused(Exception):
    """The key does not work, or there are no checks left: asking again now is pointless."""


def _reason(err, key):
    """(code, words) of a failed question. The feed explains itself in the answer's body; the key never gets into the words."""
    if type(err).__name__ in ("ConnectionError", "ConnectTimeout", "ReadTimeout", "Timeout", "SSLError", "ProxyError", "URLError"):
        return "", "no connection"
    body = getattr(getattr(err, "response", None), "text", "") or ""
    try:
        d = json.loads(body)
        code, words = str(d.get("error") or ""), str(d.get("message") or "")
    except (ValueError, AttributeError):
        code, words = "", str(err)
    words = words.replace(key, "…") if key else words
    if not code and ("401" in words or "nauthorized" in words):
        code = "unauthorized"
    return code, words[:200]


def _ask(fetch, key, path, **params):
    url = f"{BASE}/{path}" + ("?" + urlencode(params) if params else "")
    try:
        return json.loads(fetch(url, headers={"Authorization": f"Bearer {key}", "User-Agent": "ProofPick"}))
    except Exception as err:
        code, words = _reason(err, key)
        if code == "unauthorized":
            raise Refused("the key was refused. Copy it again from dino.markets, without spaces") from None
        if code == "quota_exceeded":
            raise Refused("no checks") from None
        raise ValueError(words) from None


def _stamp(t):
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _time(text):
    return datetime.fromisoformat(str(text).replace("Z", "+00:00"))


def _month(now):
    return now.astimezone(timezone.utc).strftime("%Y-%m")


def used(conn, now):
    return int(get_setting(conn, f"sporty_used_{_month(now)}", "0") or 0)


def left(conn, now):
    return max(0, MONTHLY - used(conn, now))


def _spend(conn, now, n):
    if n:
        set_setting(conn, f"sporty_used_{_month(now)}", str(used(conn, now) + n))


def _renewal(now):
    n = now.astimezone(timezone.utc)
    return f"1 {('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')[n.month % 12]}"


def _books(fetch, key):
    """The bookmakers to ask for: SportyBet Nigeria under whatever name the feed has it (None when it is gone: another country's SportyBet has other prices), and the sharp ones."""
    have = [str(b.get("key") or "") for b in _ask(fetch, key, "books").get("books") or []]
    book = next((k for k in (SPORTY, "sportybet", "sportybet_nigeria", "sportybet-ng", "sportybet-nigeria") if k in have), None)
    return book, [k for k in have if k == PINNACLE or k.startswith(EXCHANGE)]


def _book(conn):
    return get_setting(conn, "sporty_book") or SPORTY


class _Pace:
    """Keeps questions PAUSE seconds apart, counted from start to start."""
    def __init__(self):
        self.next = 0.0

    def wait(self):
        time.sleep(max(0.0, self.next - time.monotonic()))
        self.next = time.monotonic() + PAUSE


def _odds(conn, fetch, key, now, books, **params):
    """One question. Every game that comes back with a price is a check used."""
    events = _ask(fetch, key, "odds", books=",".join(books), markets="moneyline_3way", **params).get("events") or []
    _spend(conn, now, sum(1 for e in events if e.get("books")))
    return events


# ------------------------------------------------------------------------------------------------------------------------ choosing
def fair(odds):
    """(home, draw, away) chances behind three prices: each raised to the power that makes them add up to 1. On 22,200 games this fitted Pinnacle's prices best of three ways
    (favourites it called 78% won 80%). None when a price is missing."""
    if not odds or len(odds) != 3 or any(not o or o <= 1 for o in odds):
        return None
    q = [1 / o for o in odds]
    lo, hi = 0.3, 3.5
    for _ in range(60):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if sum(x ** k for x in q) > 1 else (lo, k)
    p = [x ** hi for x in q]
    return tuple(x / sum(p) for x in p)


def _name(side):
    return str((side or {}).get("name") or "") if isinstance(side, dict) else str(side or "")


def prices(event):
    """{bookmaker: (home, draw, away)} for the match result, only from bookmakers that show all three."""
    out, home, away = {}, _name(event.get("home")), _name(event.get("away"))
    for b in event.get("books") or []:
        for m in b.get("markets") or []:
            if m.get("key") != "moneyline_3way" or m.get("paused") or (m.get("period") or "game") != "game":
                continue
            got = {}
            for o in m.get("outcomes") or []:
                n = _name(o)
                side = o.get("side") or ("draw" if n.lower() == "draw" else "home" if n == home else "away" if n == away else None)
                try:
                    p = float(o.get("price"))
                except (TypeError, ValueError):
                    continue
                if side in ("home", "draw", "away") and p > 1:
                    got[side] = p
            if len(got) == 3:
                out[b.get("key")] = (got["home"], got["draw"], got["away"])
    return out


def sharp(px):
    """(chances, prices, who) from the sharpest bookmaker that has the game, or None."""
    if fair(px.get(PINNACLE)):
        return fair(px[PINNACLE]), px[PINNACLE], "Pinnacle"
    for k, o in px.items():
        if k.startswith(EXCHANGE) and fair(o) and TIGHT[0] <= sum(1 / x for x in o) <= TIGHT[1]:
            return fair(o), o, "Betfair Exchange"
    return None


def choose(event, sporty=SPORTY):
    """The one result of this game SportyBet pays too much for, or None."""
    px = prices(event)
    s, mine = sharp(px), px.get(sporty)
    if not s or not mine:
        return None
    best = max(((o * p - 1, sel, o, p) for sel, o, p in zip(("home", "draw", "away"), mine, s[0]) if o <= MAX_PRICE and MIN_OVER <= o * p - 1 + 1e-9 and o * p - 1 <= MAX_OVER), default=None)
    return {"sel": best[1], "price": best[2], "fair_p": best[3], "sharp": s[2]} if best else None


def lowest(p):
    """The lowest price still worth taking: 1% above fair, rounded up to the next hundredth."""
    return math.ceil((1 + MIN_OVER) / p * 100 - 1e-9) / 100


# ------------------------------------------------------------------------------------------------------------------------ a check
def last(conn):
    return json.loads(get_setting(conn, "sporty_last", "") or "null")


def _note(conn, now, **kw):
    old = last(conn) or {}
    d = {"day": now.astimezone().date().isoformat(), "at": now.astimezone().strftime("%H:%M"), "games": 0, "cost": 0, "listed": 0, "error": "", "note": "", **kw}
    if d["error"] and old.get("day") == d["day"]:            # a failed check keeps what the day's earlier one found
        d["games"], d["cost"], d["at"] = old["games"], old.get("cost", 0), old["at"] if old["games"] else d["at"]
    set_setting(conn, "sporty_last", json.dumps(d))


def _soccer(fetch, key):
    """The feed's football leagues: [(its name for it, the name people use)]."""
    all_ = [g for g in _ask(fetch, key, "leagues").get("leagues") or [] if g.get("league") and "outright" not in str(g.get("kind") or "")]
    return [(str(g["league"]), str(g.get("name") or g["league"])) for g in [g for g in all_ if g.get("sport") == "soccer"] or [g for g in all_ if g.get("sport") == "football"]]


def _leagues(conn, fetch, key, now):
    """(leagues SportyBet is known to price, leagues to find out about)."""
    seen = {r["league"]: r for r in conn.execute("SELECT * FROM sporty_leagues")}
    cut = (now - timedelta(days=SWEEP_DAYS)).date().isoformat()
    known, new = [], []
    listed = _soccer(fetch, key)
    if not listed:
        raise ValueError("it lists no football leagues")
    for lg, name in listed:
        r = seen.get(lg)
        if not r:
            conn.execute("INSERT OR IGNORE INTO sporty_leagues (league, name) VALUES (?,?)", (lg, name))
        if r and r["has"]:
            known.append(lg)
        elif not r or not r["asked"] or r["asked"] <= cut:
            new.append(lg)
    conn.commit()
    return known, new


def _app_games(conn, day):
    """The app's own games around a day: (kick-off or None, listing)."""
    rows = conn.execute("SELECT date, time, home, away, odds_h FROM fixtures WHERE date BETWEEN ? AND ?", (str(day - timedelta(days=1)), str(day + timedelta(days=1)))).fetchall()
    return [(kickoff.utc(f["date"], f["time"]), f) for f in rows]


def _not_first_team(league, home, away):
    """A women's, youth or reserve side shares its club's name, so it must never be taken for the club's first team."""
    return any(w in str(league or "").lower() for w in OTHER_TEAMS) or any(re.search(r"\b(w|women|ladies|u-?\d\d|ii|iii|b|res|reserves?|youth)\)?$", t.strip(), re.I) for t in (home, away))


def _same_game(event, ours):
    """The app's own listing of this game, or None. The names must fit, and so must the kick-off."""
    start, home, away = _time(event["start_time"]), _name(event.get("home")), _name(event.get("away"))
    if _not_first_team(event.get("league"), home, away):
        return None
    return next((f for k, f in ours if (k is None or abs(k - start) <= timedelta(hours=2)) and names.same_game(home, away, f["home"], f["away"])), None)


def _save(conn, event, names_of, now, ours, book):
    """Keeps what one game showed. Returns True when both SportyBet and a sharp price were there."""
    px = prices(event)
    s, mine = sharp(px), px.get(book)
    eid, start, stamp = str(event["id"]), _time(event["start_time"]), now.astimezone().isoformat(timespec="minutes")
    row = conn.execute("SELECT sel FROM sporty_picks WHERE eid=?", (eid,)).fetchone()
    if row:
        i = ("home", "draw", "away").index(row["sel"])
        conn.execute("UPDATE sporty_picks SET now_price=?, now_fair=COALESCE(?, now_fair), seen_at=? WHERE eid=?", (mine[i] if mine else None, s[0][i] if s else None, stamp, eid))
    else:
        got = choose(event, book)
        if got:
            conn.execute("INSERT INTO sporty_picks (eid, day, start, league, home, away, sel, price, fair_p, sharp, made_at, now_price, now_fair, seen_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (eid, start.astimezone().date().isoformat(), _stamp(start), names_of.get(event.get("league")) or str(event.get("league") or ""), _name(event.get("home")), _name(event.get("away")),
                          got["sel"], got["price"], got["fair_p"], got["sharp"], stamp, got["price"], got["fair_p"], stamp))
    if s:
        f = _same_game(event, ours)
        if f:
            if not f["odds_h"]:
                conn.execute("UPDATE fixtures SET odds_h=?, odds_d=?, odds_a=? WHERE date=? AND home=? AND away=?", (*s[1], f["date"], f["home"], f["away"]))
            extlines.record_odds(conn, SOURCE, f["date"], f["home"], f["away"], *s[1])
    return bool(s and mine)


def check(conn, fetch, now=None, progress=None):
    """Reads today's games that have not started. The outcome is kept in last(): problems are said there, never raised."""
    now = now or datetime.now(timezone.utc)
    ensure(conn)
    key = (get_setting(conn, KEY) or "").strip()
    if not key:
        return _note(conn, now, error="no key saved yet")
    full = f"this month's {MONTHLY:,} free checks are used up. They come back on {_renewal(now)}"
    if left(conn, now) <= RESERVE:
        return _note(conn, now, error=full)
    tell = progress or (lambda done, total: None)
    try:
        book, sharps = _books(fetch, key)
        if not book:
            return _note(conn, now, error="the feed has no SportyBet Nigeria prices at the moment")
        set_setting(conn, "sporty_book", book)
        known, new = _leagues(conn, fetch, key, now)
        steps, failed, games, cost, stopped, pace = len(known) + len(new), 0, 0, 0, False, _Pace()
        for i, lg in enumerate(new):                         # which leagues does SportyBet price at all? One game each settles it, and costs nothing where he is not listed
            tell(i, steps)
            if left(conn, now) <= RESERVE:
                stopped = True
                break
            pace.wait()
            try:
                has = bool(_odds(conn, fetch, key, now, [book], league=lg, limit=1, start_after=_stamp(now), start_before=_stamp(now + timedelta(days=8))))
                conn.execute("UPDATE sporty_leagues SET has=?, asked=? WHERE league=?", (int(has), now.date().isoformat(), lg))
                known += [lg] * has
                conn.commit()
            except ValueError:
                failed += 1
        steps = len(new) + len(known)
        names_of = {r["league"]: r["name"] for r in conn.execute("SELECT league, name FROM sporty_leagues")}
        local = now.astimezone()
        midnight = (local.replace(tzinfo=None, hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).astimezone()
        ours = _app_games(conn, local.date())
        for i, lg in enumerate(known):
            tell(len(new) + i, steps)
            if left(conn, now) <= RESERVE:
                stopped = True
                break
            pace.wait()
            try:
                for e in _odds(conn, fetch, key, now, [book, *sharps], league=lg, limit=100, start_after=_stamp(now), start_before=_stamp(midnight)):
                    cost += bool(e.get("books"))
                    games += _save(conn, e, names_of, now, ours, book)
                conn.commit()
            except (ValueError, KeyError):
                failed += 1
        tell(steps, steps)
        settle(conn, fetch, now)
    except Refused as err:
        if str(err) == "no checks":
            _spend(conn, now, left(conn, now))
            return _note(conn, now, error=full)
        return _note(conn, now, error=str(err))
    except ValueError as err:
        return _note(conn, now, error=f"the feed did not answer ({err})")
    day = local.date().isoformat()
    _note(conn, now, games=games, cost=cost, listed=conn.execute("SELECT COUNT(*) FROM sporty_picks WHERE day=? AND start>?", (day, _stamp(now))).fetchone()[0], error=full if stopped else "",
          note=f"{failed} league{'s' if failed != 1 else ''} did not answer" if failed else "")


def run(conn, fetch, now=None, auto=False, progress=None):
    """A check, with its outcome on the source's line in Settings. auto: a refresh is asking, so a day that has been checked only gets its final scores."""
    now = now or datetime.now(timezone.utc)
    ensure(conn)
    src = conn.execute("SELECT id, enabled FROM sources WHERE kind='sporty' ORDER BY builtin DESC LIMIT 1").fetchone()
    if src and not src["enabled"]:
        return None if auto else _note(conn, now, error="this source is turned off in Settings, under Data sources")
    state = last(conn) or {}
    if auto and not (get_setting(conn, KEY) or "").strip():
        return None
    if auto and state.get("day") == now.astimezone().date().isoformat() and not state["error"]:
        return settle(conn, fetch, now)
    check(conn, fetch, now, progress)
    s = last(conn)
    text = f"failed: {s['error']}" if s["error"] else f"{s['games']} games with a SportyBet and a sharp price, {s['listed']} listed · {used(conn, now):,} of {MONTHLY:,} checks used this month" + (f" · {s['note']}" if s["note"] else "")
    if src:
        conn.execute("UPDATE sources SET last_status=?, last_run=? WHERE id=?", (text, now.astimezone().strftime("%Y-%m-%d %H:%M"), src["id"]))
        conn.commit()


def probe(conn, fetch, now=None):
    """What the Test button says: does this key really bring SportyBet Nigeria's prices, with a sharp price beside them? Uses a few checks."""
    now = now or datetime.now(timezone.utc)
    ensure(conn)
    key = (get_setting(conn, KEY) or "").strip()
    if not key:
        return "failed: no key saved yet"
    try:
        book, sharps = _books(fetch, key)
        if not book:
            return "failed: the key works, but the feed has no SportyBet Nigeria prices at the moment"
        big = lambda lg, name: next((i for i, w in enumerate(BIG) if w in f"{lg} {name}".lower().replace("_", " ")), len(BIG))
        for lg in [lg for lg, name in sorted(_soccer(fetch, key), key=lambda x: big(*x)) if not any(w in lg.lower() for w in OTHER_TEAMS)][:12]:
            try:
                ev = _odds(conn, fetch, key, now, [book, *sharps], league=lg, limit=5)
            except ValueError:
                continue
            if not ev:
                continue
            px = [prices(e) for e in ev]
            mine, both = sum(book in p for p in px), sum(book in p and sharp(p) is not None for p in px)
            if not mine:
                return f"failed: the key works, but no SportyBet Nigeria price came back for {len(ev)} coming games"
            return f"OK: SportyBet Nigeria on {mine} of {len(ev)} coming games, with a sharp price on {both}. {left(conn, now):,} of {MONTHLY:,} free checks left this month"
        return "OK: the key works, but none of the big leagues has a coming game right now, so no price could be tried yet"
    except Refused as err:
        return "failed: " + (f"this month's free checks are used up until {_renewal(now)}" if str(err) == "no checks" else str(err))
    except ValueError as err:
        return f"failed: {err}"


# ------------------------------------------------------------------------------------------------------------------------ grading
def settle(conn, fetch, now=None):
    """Fills in final scores, and the fair price the market ended on. The feed's scores are free once the bookmakers have taken a finished game down; it keeps them three days."""
    now = now or datetime.now(timezone.utc)
    ensure(conn)
    key = (get_setting(conn, KEY) or "").strip()
    open_ = conn.execute("SELECT * FROM sporty_picks WHERE hg IS NULL AND void=0 AND start<=? AND start>=?", (_stamp(now - GRADE_AFTER), _stamp(now - GIVE_UP))).fetchall()
    ask = [p["eid"] for p in open_ if _time(p["start"]) > now - timedelta(days=3, hours=6)]
    if key and ask:
        try:
            for i in range(0, len(ask), 100):
                for e in _odds(conn, fetch, key, now, [_book(conn)], event_ids=",".join(ask[i:i + 100]), status="all", limit=100):
                    how, sc = str((e.get("result") or {}).get("ended_by") or "").lower(), e.get("score") or {}
                    if e.get("status") != "finished" and not how:
                        continue
                    if any(w in how for w in NOT_90) or (e.get("result") or {}).get("shootout"):
                        conn.execute("UPDATE sporty_picks SET void=1 WHERE eid=?", (str(e.get("id")),))
                        continue
                    try:
                        conn.execute("UPDATE sporty_picks SET hg=?, ag=? WHERE eid=?", (int(sc["home"]), int(sc["away"]), str(e.get("id"))))
                    except (KeyError, TypeError, ValueError):
                        pass                             # no score kept for this league: the app's own results may have it
                conn.commit()                            # nothing stays locked while the next question is out
        except (Refused, ValueError):
            pass
    from scoresense.divisions import is_cup
    for p in conn.execute("SELECT * FROM sporty_picks WHERE void=0 AND (hg IS NULL OR final_p IS NULL) AND start<=? AND start>=?", (_stamp(now - GRADE_AFTER), _stamp(now - GIVE_UP))).fetchall():
        if _not_first_team(p["league"], p["home"], p["away"]):
            continue
        day = datetime.fromisoformat(p["day"]).date()
        m = next((m for m in conn.execute("SELECT * FROM matches WHERE hg IS NOT NULL AND date BETWEEN ? AND ?", (str(day - timedelta(days=1)), str(day + timedelta(days=1))))
                  if names.same_game(p["home"], p["away"], m["home"], m["away"])), None)
        if not m:
            continue
        if p["hg"] is None and not is_cup(m["league"]):      # a cup score can include extra time
            conn.execute("UPDATE sporty_picks SET hg=?, ag=? WHERE eid=?", (m["hg"], m["ag"], p["eid"]))
        close = extlines.closing_price(conn, m)
        if close and m["odds_src"] != "saved:" + SOURCE:     # its own saved price would only agree with itself
            conn.execute("UPDATE sporty_picks SET final_p=? WHERE eid=?", (close[("home", "draw", "away").index(p["sel"])], p["eid"]))
    conn.commit()


def _won(p):
    return p["sel"] == ("home" if p["hg"] > p["ag"] else "draw" if p["hg"] == p["ag"] else "away")


def record(conn):
    ensure(conn)
    done = [dict(p) for p in conn.execute("SELECT * FROM sporty_picks WHERE hg IS NOT NULL AND void=0 ORDER BY start DESC")]
    judged = [p for p in done if p["final_p"]]
    n, won = len(done), [p for p in done if _won(p)]
    return {"n": n, "won": len(won), "back": 100 * sum(p["price"] for p in won) / n if n else None, "beat": sum(p["price"] * p["final_p"] > 1 for p in judged), "beat_n": len(judged), "picks": done}


# ------------------------------------------------------------------------------------------------------------------------ page
def _who(p):
    return "The draw" if p["sel"] == "draw" else (p["home"] if p["sel"] == "home" else p["away"]) + " to win"


def _good(p):
    """Is SportyBet's latest price for this pick still worth taking?"""
    return p["now_price"] is not None and p["now_price"] >= lowest(p["now_fair"] or p["fair_p"]) - 1e-9


def _pick(p):
    q = p["now_fair"] or p["fair_p"]
    w, low, price, good = round(q * 100), lowest(q), p["now_price"], _good(p)
    line = lambda a, b: f"<div style='display:flex;justify-content:space-between;gap:12px;margin-top:8px'><span class='mut' style='font-size:13.5px'>{a}</span><span style='white-space:nowrap'>{b}</span></div>"
    head = (f"<div style='display:flex;justify-content:space-between;align-items:baseline;gap:12px'><b style='font-size:18px'>{escape(_who(p))}</b>"
            f"<b class='{'pos' if good else 'mut'}' style='font-size:24px'>{f'{price:.2f}' if price else '–'}</b></div>"
            f"<div class='mut'>{escape(p['home'])} v {escape(p['away'])}<br>{escape(p['league'])} · {_time(p['start']).astimezone():%H:%M}</div>")
    if not good:
        return (f"<div class='card' style='margin-top:12px;opacity:.7'>{head}<p style='margin:10px 0 0'><b style='color:var(--no)'>Skip it.</b> "
                + (f"It paid {p['price']:.2f} at {escape(p['made_at'][11:16])} and has dropped below {low:.2f}." if price else "SportyBet has taken this price down.") + "</p></div>")
    return (f"<div class='card' style='margin-top:12px'>{head}"
            "<div style='display:flex;height:28px;border-radius:8px;overflow:hidden;margin:12px 0 4px;font-size:13px;font-weight:700;text-align:center;line-height:28px'>"
            f"<div style='width:{w}%;background:var(--okbg);color:var(--ok)'>Wins {w}%</div><div style='flex:1;background:var(--nobg);color:var(--no)'>Loses {100 - w}%</div></div>"
            + line("Fair price", f"{1 / q:.2f}") + line("SportyBet pays", f"<b class='pos'>{(price * q - 1) * 100:.1f}% more</b>") + line("Skip it if the price is now below", f"<b>{low:.2f}</b>") + "</div>")


def _record_card(rec, waiting):
    out = "<div class='card' style='margin-top:22px'><h3 style='font-size:18px'>Is it working?</h3>"
    if not rec["n"] and not waiting:
        return out + "<p class='mut'>Nothing listed yet. Every price listed here is saved and marked won or lost by itself, whether you bet on it or not.</p></div>"
    if rec["n"]:
        out += (f"<p style='margin:8px 0 4px'><b class='pos' style='font-size:24px'>{rec['won']} of {rec['n']}</b> won. For every 100 staked, <b>{rec['back']:.0f}</b> came back.</p>"
                + (f"<p style='margin:4px 0 12px'>{rec['beat']} of {rec['beat_n']} prices beat the final fair price.</p>" if rec["beat_n"] else ""))
    out += f"<div style='height:10px;border-radius:6px;background:var(--chip);overflow:hidden;margin-top:12px'><div style='width:{min(100, 100 * rec['n'] // JUDGE)}%;height:10px;background:var(--acc)'></div></div>"
    out += (f"<p class='mut' style='margin:6px 0 12px'>{rec['n']} of {JUDGE} finished. Too early to judge: luck still decides most of it.</p>" if rec["n"] < JUDGE else
            f"<p class='mut' style='margin:6px 0 12px'>{rec['n']} finished. It works only if more than 100 comes back and most prices beat the final fair price.</p>")
    trs = "".join(f"<tr><td style='text-align:left'><b style='color:#eee'>{escape(_who(p))}</b><br><span class='mut' style='font-size:12px'>{p['day'][8:10]}/{p['day'][5:7]} · {escape(p['home'])} v {escape(p['away'])}</span></td>"
                  f"<td>{p['price']:.2f}</td><td>{f'{1 / p_:.2f}' if (p_ := p['final_p']) else '–'}</td>"
                  + (f"<td><b style='color:var(--{'ok' if _won(p) else 'no'})'>{'Won' if _won(p) else 'Lost'}</b><br><span class='mut' style='font-size:12px'>{p['hg']}-{p['ag']}</span></td></tr>" if p["hg"] is not None
                     else "<td class='mut'>Waiting</td></tr>") for p in (waiting + rec["picks"])[:60])
    return out + f"<table class='pt'><tr><th style='text-align:left'>Pick</th><th>Price</th><th>Final fair</th><th>Result</th></tr>{trs}</table></div>"


def render(conn, now=None, running=None):
    """running = (done, total) while a check is under way."""
    now = now or datetime.now(timezone.utc)
    ensure(conn)
    day, at = now.astimezone().date().isoformat(), _stamp(now)
    state = last(conn) or {}
    fresh = state.get("day") == day
    live = [dict(p) for p in conn.execute("SELECT * FROM sporty_picks WHERE day=? AND start>? ORDER BY COALESCE(now_fair, fair_p) DESC", (day, at))] if fresh else []
    waiting = [dict(p) for p in conn.execute("SELECT * FROM sporty_picks WHERE hg IS NULL AND void=0 AND start<=? AND start>=? ORDER BY start DESC", (at, _stamp(now - GIVE_UP)))]
    body = "<h1><i>SportyBet</i> prices</h1><p class='sub' style='margin-bottom:14px'>Only the ones that pay more than the fair price.</p>"
    button = lambda t: f"<form method='post' action='/sporty/check'><button class='go' style='white-space:nowrap'>{t}</button></form>"
    if not (get_setting(conn, KEY) or "").strip():
        body += (f"<div class='card'><h3>It needs a free key</h3><p>1. Open <a href='{SITE}'>dino.markets</a> and sign up. No card is needed.<br>2. Copy your key.<br>"
                 "3. Paste it in <a href='/settings'>Settings</a>, under Data sources, and save it. The app tries it at once.</p></div>")
    elif running:
        body += (f"<div class='card'><b>Checking prices… {running[0]} of {running[1]} leagues</b><p class='mut'>The first check looks through every league the feed has and takes about four minutes. Later ones take about half a minute. "
                 "You can leave this page.</p></div><script>setTimeout(function(){location.reload();},4000);</script>")
    else:
        n = left(conn, now)
        if fresh and state["games"]:
            head = (f"<b style='font-size:20px'>{sum(map(_good, live))} of {state['games']} games</b><div class='mut'>Checked at {escape(state['at'])}</div>", button("Check again"),
                    f"Checking again uses about {state.get('cost') or state['games']} of your {n:,} free checks left this month.")
        else:
            head = ("<b style='font-size:18px'>Not checked yet today</b>" if not fresh else "<b style='font-size:18px'>No games found</b>", button("Check now"), f"{n:,} free checks left this month. Each game uses one.")
        body += (f"<div class='card'><div style='display:flex;justify-content:space-between;align-items:center;gap:12px'><div>{head[0]}</div>{head[1]}</div>"
                 f"<p class='mut' style='margin:10px 0 0'>{head[2]}</p></div>")
    if fresh and state.get("error"):
        body += f"<div class='msg err'>The last check stopped: {escape(state['error'])}.</div>"
    if fresh and state.get("note"):
        body += f"<p class='mut'>{escape(state['note'][:1].upper() + state['note'][1:])}.</p>"
    body += "".join(_pick(p) for p in live)
    if fresh and state["games"] and not live and not running:
        body += "<div class='card' style='margin-top:12px'><b>Nothing pays more than it should right now.</b><p class='mut' style='margin-bottom:0'>That is normal. In past games about 5 in 100 did at one bookmaker, so some days have none.</p></div>"
    return (body + _record_card(record(conn), waiting)
            + "<div class='card' style='margin-top:12px'><h3>How it chooses</h3><p class='mut' style='line-height:1.5;margin-bottom:0'>The fair price is Pinnacle's price with its cut taken out, or Betfair Exchange's when Pinnacle has none. "
              "A game is listed when SportyBet pays at least 1% more than that. Win and draw prices only, up to 6.00. Every listed price is saved and graded, whether you bet on it or not. "
              "At four other bookmakers this returned 106 for every 100 staked over three past seasons, but less each time: 112, 106, then 102.</p></div>")

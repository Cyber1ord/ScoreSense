"""News mood, saved and graded before it is ever used. For each upcoming game the free GDELT news feed gives the average tone of English football news
about each team over the last two days. The numbers are saved before kick-off (never after) and compared, once games finish, with what the market missed.
Nothing here changes a chance: the mood only counts if the check below shows it predicts something the closing price did not."""
import json
import math
import time
from html import escape
from urllib.parse import quote

from scoresense import ainews, extlines, kickoff

SCHEMA = """
CREATE TABLE IF NOT EXISTS buzz_log (
    day TEXT, home TEXT, away TEXT, h_tone REAL, a_tone REAL, h_n INTEGER, a_n INTEGER, fetched TEXT,
    UNIQUE(day, home, away)
);
"""
URL = "https://api.gdeltproject.org/api/v2/doc/doc?query={q}&mode=timelinetone&format=json&timespan=2d"
MIN_JUDGE = 200          # finished games before the check is read
LIMIT = 8                # games per refresh: the feed asks for one request every 5 seconds
PAUSE = 5


def ensure(conn):
    conn.executescript(SCHEMA)


def tone(team, get):
    """(average tone, number of readings) for one team, or None when the feed has nothing usable. Tone runs about -10 (bad news) to +10 (good news)."""
    q = quote(f'"{team}" (football OR soccer) sourcelang:english', safe="")
    try:
        data = json.loads(get(URL.format(q=q)))
        vals = [float(p["value"]) for s in data.get("timeline", []) for p in s.get("data", []) if p.get("value") is not None]
    except (ValueError, TypeError, KeyError, AttributeError):
        return None
    return (round(sum(vals) / len(vals), 3), len(vals)) if vals else None


def run(conn, get, today, days=2, limit=LIMIT, now=None, sleep=time.sleep):
    """Save the mood for the next days' games not yet read today. Returns (games saved, status, errors)."""
    ensure(conn)
    marks = ",".join("?" * len(ainews.PRIORITY))
    fixtures = conn.execute("SELECT date, league, home, away FROM fixtures WHERE date BETWEEN ? AND date(?, '+%d day') AND league IN (%s) "
                            "ORDER BY date, time" % (days, marks), (today, today, *ainews.PRIORITY)).fetchall()
    done, saved, errs = 0, 0, []
    for f in fixtures:
        if kickoff.started(conn, f["date"], f["home"], f["away"], kickoff.clock(today, now)):
            continue                      # mood read after kick-off is not pre-match: never ask, never save
        if conn.execute("SELECT 1 FROM buzz_log WHERE day=? AND home=? AND away=? AND fetched=?", (f["date"], f["home"], f["away"], today)).fetchone():
            continue
        if done >= limit:
            break
        done += 1
        try:
            h = tone(f["home"], get)
            sleep(PAUSE)
            a = tone(f["away"], get)
            sleep(PAUSE)
        except Exception as e:
            errs.append(f"{f['home']} v {f['away']}: {str(e)[:120]}")
            if len(errs) >= 3:
                break
            continue
        conn.execute("INSERT OR REPLACE INTO buzz_log VALUES (?,?,?,?,?,?,?,?)",
                     (f["date"], f["home"], f["away"], h[0] if h else None, a[0] if a else None, h[1] if h else 0, a[1] if a else 0, today))
        saved += 1
    conn.commit()
    return saved, f"News mood saved for {saved} games ({done} asked)", errs[:3]


def evaluate(conn):
    """{"n", "waiting", "corr", "ci"}: over finished games with both moods and a closing price, the correlation between (home mood - away mood)
    and how much more the home side won than the closing price said. 0 means the mood told us nothing the market did not know."""
    ensure(conn)
    xs, ys, waiting = [], [], 0
    for r in conn.execute("SELECT * FROM buzz_log WHERE h_tone IS NOT NULL AND a_tone IS NOT NULL").fetchall():
        m = conn.execute("SELECT * FROM matches WHERE date=? AND home=? AND away=? AND hg IS NOT NULL", (r["day"], r["home"], r["away"])).fetchone()
        close = extlines.closing_price(conn, m) if m else None
        if not close:
            waiting += 1
            continue
        xs.append(r["h_tone"] - r["a_tone"])
        ys.append((1.0 if m["hg"] > m["ag"] else 0.0) - close[0])
    n = len(xs)
    out = {"n": n, "waiting": waiting, "corr": None, "ci": None}
    if n >= 3:
        mx, my = sum(xs) / n, sum(ys) / n
        sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
        sy = math.sqrt(sum((y - my) ** 2 for y in ys))
        if sx and sy:
            out["corr"] = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)
            out["ci"] = 1.96 / math.sqrt(n)
    return out


def card(conn):
    head = "<div class='card'><h3>Does news mood add anything?</h3>"
    ensure(conn)
    logged = conn.execute("SELECT COUNT(*) FROM buzz_log").fetchone()[0]
    if not logged:
        return head + ("<p class='mut'>Nothing logged yet. On each refresh the app saves the average tone of English football news about both teams of the next games "
                       "(free GDELT feed). After the games finish this card checks whether the mood told you anything the closing price did not.</p></div>")
    ev = evaluate(conn)
    if ev["corr"] is None:
        res = f"<p>{logged} games logged, {ev['n']} finished and checked so far.</p>"
    else:
        res = (f"<p>{ev['n']} finished games. Link between mood and what the market missed: <b>{ev['corr']:+.2f}</b> <span class='mut'>±{ev['ci']:.2f}</span>. "
               f"{ev['waiting']} more are waiting for a closing price.</p>")
    verdict = (f"Too few to judge: a real read needs about {MIN_JUDGE} finished games (this is {ev['n']})." if ev["n"] < MIN_JUDGE else
               "It counts only if the range (± shown) stays away from zero. Close to zero means the market already knew.")
    return head + res + "<p class='mut'>1 means teams with better news mood always beat the market, 0 means no link. " + escape(verdict) + "</p></div>"

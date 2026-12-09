"""Vitibet (vitibet.com) quick tips: its own chances, INDEX, score tip and pick for each game.
A third opinion next to the APP model and the MARKET odds. Read only from the quick-tips page,
which the site's robots.txt allows. Fetched only when you press Refresh."""
import re
from datetime import date as _date, timedelta

URL = "https://www.vitibet.com/index.php?clanek=quicktips&sekce=fotbal&lang=en"

SCHEMA = """
CREATE TABLE IF NOT EXISTS viti (
    date TEXT, time TEXT, league TEXT, home TEXT, away TEXT, fid TEXT,
    idx REAL, p1 REAL, px REAL, p2 REAL, tip TEXT, tip_score TEXT, saved_at TEXT,
    UNIQUE(date, home, away)
);
"""


def _text(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()


def parse_tips(html):
    """Games that are still to be played AND have a published tip. Live or finished games are skipped on purpose."""
    out, league = [], ""
    for m in re.finditer(r"class='league-title'>([^<]*)<|class='livescore-match-row'(.*?)</a>", html, re.S):
        if m.group(1) is not None:
            league = _text(m.group(1))
            continue
        b = m.group(2)
        if "data-status='scheduled'" not in b or "idx-val" not in b:
            continue
        names = re.findall(r"class='livescore-team-name'>([^<]*)<", b)
        when = re.search(r"data-time='(\d{4}-\d\d-\d\d)T(\d\d:\d\d)", b)
        idx = re.search(r"idx-val'>([+-]?[\d.]+)<", b)
        pct = re.findall(r"<div class='prob-val'>(\d+)%</div>", b)
        circle = re.search(r"tip-indicator-circle'[^>]*>([^<]+)<", b)
        score = re.search(r"livescore-score-combined'[^>]*>(\d+-\d+)<", b)
        fid = re.search(r"data-fid='(\d+)'", b)
        if len(names) != 2 or not when or len(pct) != 3:
            continue
        out.append({"date": when.group(1), "time": when.group(2), "league": league, "home": _text(names[0]), "away": _text(names[1]),
                    "fid": fid.group(1) if fid else "", "idx": float(idx.group(1)) if idx else None,
                    "p1": int(pct[0]) / 100, "px": int(pct[1]) / 100, "p2": int(pct[2]) / 100,
                    "tip": circle.group(1).strip() if circle else None, "tip_score": score.group(1) if score else None})
    return out


def top_pick(r):
    """Its most likely single outcome: 'h', 'd' or 'a'."""
    return max(zip("hda", (r["p1"], r["px"], r["p2"])), key=lambda kv: kv[1])[0]


def run_vitibet(conn, fetch):
    """Download today's tips. Returns (rows, status, errors); the caller names and saves the rows."""
    try:
        html = fetch(URL, headers={"User-Agent": "ScoreSense (personal use; fetched only when the user presses Refresh)"})
    except Exception as err:
        return [], "failed", [f"{URL}: {err}"]
    rows = parse_tips(html)
    return rows, f"{len(rows)} Vitibet tips for games still to be played", []


def save(conn, rows, now=""):
    """Newest pre-match tip wins (they can shift a little before kick-off). Returns how many rows were written."""
    n = 0
    for r in rows:
        conn.execute("INSERT INTO viti (date,time,league,home,away,fid,idx,p1,px,p2,tip,tip_score,saved_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?) "
                     "ON CONFLICT(date,home,away) DO UPDATE SET time=excluded.time, idx=excluded.idx, p1=excluded.p1, px=excluded.px, "
                     "p2=excluded.p2, tip=excluded.tip, tip_score=excluded.tip_score, saved_at=excluded.saved_at",
                     (r["date"], r["time"], r["league"], r["home"], r["away"], r["fid"], r["idx"], r["p1"], r["px"], r["p2"], r["tip"], r["tip_score"], now))
        n += 1
    conn.commit()
    return n


def _outcome(score):
    h, a = (int(x) for x in score.split("-"))
    return "h" if h > a else "a" if h < a else "d"


def graded(conn):
    """Every saved tip with the real result when known: pick_hit (its top chance), tip_hit (its 1 / 1X / X2 / 2 covers the result),
    score_hit (the outcome of its score tip)."""
    out = []
    for t in conn.execute("SELECT * FROM viti ORDER BY date DESC, time DESC, home").fetchall():
        t = dict(t)
        d = _date.fromisoformat(t["date"])
        m = conn.execute("SELECT hg, ag FROM matches WHERE home=? AND away=? AND date BETWEEN ? AND ? AND hg IS NOT NULL",
                         (t["home"], t["away"], (d - timedelta(days=1)).isoformat(), (d + timedelta(days=1)).isoformat())).fetchone()
        t["result"] = ("h" if m["hg"] > m["ag"] else "a" if m["hg"] < m["ag"] else "d") if m else None
        t["score"] = f"{m['hg']}-{m['ag']}" if m else None
        r = t["result"]
        t["pick_hit"] = None if r is None else top_pick(t) == r
        code = {"1": "h", "X": "d", "2": "a"}
        t["tip_hit"] = None if r is None or not t["tip"] else r in {code[c] for c in t["tip"] if c in code}
        t["score_hit"] = None if r is None or not t["tip_score"] else _outcome(t["tip_score"]) == r
        out.append(t)
    return out


def summary(items):
    s = {}
    for k in ("pick", "tip", "score"):
        done = [t for t in items if t[f"{k}_hit"] is not None]
        s[k] = (sum(t[f"{k}_hit"] for t in done), len(done))
    return s


def lookup(conn, day, home, away):
    """Its tip for one game (the date may differ by a day between sources), or None."""
    d = _date.fromisoformat(day)
    r = conn.execute("SELECT * FROM viti WHERE home=? AND away=? AND date BETWEEN ? AND ? ORDER BY date LIMIT 1",
                     (home, away, (d - timedelta(days=1)).isoformat(), (d + timedelta(days=1)).isoformat())).fetchone()
    return dict(r) if r else None


def compare(conn):
    """Fair duel: only games that are finished and that both the APP model (saved before kick-off) and Vitibet predicted."""
    n = app = viti = 0
    for t in graded(conn):
        if t["result"] is None:
            continue
        p = conn.execute("SELECT p_h, p_d, p_a FROM predictions WHERE home=? AND away=? AND fixture_date BETWEEN ? AND ? ORDER BY made_at LIMIT 1",
                         (t["home"], t["away"], (_date.fromisoformat(t["date"]) - timedelta(days=1)).isoformat(),
                          (_date.fromisoformat(t["date"]) + timedelta(days=1)).isoformat())).fetchone()
        if not p:
            continue
        n += 1
        viti += bool(t["pick_hit"])
        app += max(zip("hda", (p["p_h"], p["p_d"], p["p_a"])), key=lambda kv: kv[1])[0] == t["result"]
    return {"n": n, "app": app, "viti": viti}

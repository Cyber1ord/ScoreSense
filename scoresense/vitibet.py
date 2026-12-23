"""Vitibet (vitibet.com) quick tips: its own chances, INDEX, score tip and pick for each game.
A third opinion next to the APP model and the MARKET odds. Read only from the quick-tips page,
which the site's robots.txt allows. Fetched only when you press Refresh."""
import re
from datetime import date as _date, timedelta

from scoresense import kickoff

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
        out.append({"date": when.group(1), "time": kickoff.to_phone(when.group(1), when.group(2), "cet"), "league": league, "home": _text(names[0]), "away": _text(names[1]),
                    "fid": fid.group(1) if fid else "", "idx": float(idx.group(1)) if idx else None,
                    "p1": int(pct[0]) / 100, "px": int(pct[1]) / 100, "p2": int(pct[2]) / 100,
                    "tip": circle.group(1).strip() if circle else None, "tip_score": score.group(1) if score else None})
    return out


def top_pick(r):
    """Its most likely single outcome: 'h', 'd' or 'a'."""
    return max(zip("hda", (r["p1"], r["px"], r["p2"])), key=lambda kv: kv[1])[0]


def add_missing_fixtures(conn, rows):
    """Games Vitibet lists that no other source gave us (Poland, Algeria, Romania 2...) become fixtures with no bookmaker odds,
    stored as "VB:<its league>". They show on the Football page with Vitibet's tip only. Returns how many were added."""
    n = 0
    for r in rows:
        d = _date.fromisoformat(r["date"])
        lo, hi = (d - timedelta(days=1)).isoformat(), (d + timedelta(days=1)).isoformat()
        known = conn.execute("SELECT home, away FROM fixtures WHERE date BETWEEN ? AND ?", (lo, hi)).fetchall()
        if any(_same_team(r["home"], k[0]) and _same_team(r["away"], k[1]) for k in known):
            if r["time"]:
                conn.execute("UPDATE fixtures SET time=? WHERE date=? AND home=? AND away=? AND league LIKE 'VB:%'", (r["time"], r["date"], r["home"], r["away"]))
            continue
        n += conn.execute("INSERT OR IGNORE INTO fixtures (date, time, league, home, away, odds_h, odds_d, odds_a) VALUES (?,?,?,?,?,NULL,NULL,NULL)",
                          (r["date"], r["time"], "VB:" + (r["league"] or "Other"), r["home"], r["away"])).rowcount
    conn.commit()
    return n


def run_vitibet(conn, fetch):
    """Download today's tips. Returns (rows, status, errors); the caller names and saves the rows."""
    try:
        html = fetch(URL, headers={"User-Agent": "ProofPick (personal use; fetched only when the user presses Refresh)"})
    except Exception as err:
        return [], "failed", [f"{URL}: {err}"]
    rows = parse_tips(html)
    return rows, f"{len(rows)} Vitibet tips for games still to be played", []


def save(conn, rows, now=""):
    """Newest pre-match tip wins (they can shift a little before kick-off). Returns how many rows were written."""
    n = 0
    for r in rows:
        vals = (r["time"], r["idx"], r["p1"], r["px"], r["p2"], r["tip"], r["tip_score"], now, r["date"], r["home"], r["away"])
        cur = conn.execute("UPDATE viti SET time=?, idx=?, p1=?, px=?, p2=?, tip=?, tip_score=?, saved_at=? WHERE date=? AND home=? AND away=?", vals)
        if not cur.rowcount:   # (no ON CONFLICT upsert: older SQLite versions on phones do not know it)
            conn.execute("INSERT INTO viti (date,time,league,home,away,fid,idx,p1,px,p2,tip,tip_score,saved_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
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


def _same_team(a, b):
    """Two spellings of one club: equal, one inside the other, or sharing a distinctive word (5+ letters). A second team is never the first."""
    import unicodedata

    from scoresense.names import which_team

    def toks(x):
        t = unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower()
        return {w for w in re.split(r"[^a-z0-9]+", t) if w}
    ta, tb = toks(a), toks(b)
    if not ta or not tb or which_team(a) != which_team(b):
        return False
    return ta == tb or ta <= tb or tb <= ta or any(len(w) >= 5 for w in ta & tb)


def lookup(conn, day, home, away):
    """Its tip for one game (the date may differ by a day between sources; both team names may be spelled differently), or None."""
    d = _date.fromisoformat(day)
    lo, hi = (d - timedelta(days=1)).isoformat(), (d + timedelta(days=1)).isoformat()
    r = conn.execute("SELECT * FROM viti WHERE home=? AND away=? AND date BETWEEN ? AND ? ORDER BY date LIMIT 1", (home, away, lo, hi)).fetchone()
    if r:
        return dict(r)
    for r in conn.execute("SELECT * FROM viti WHERE date BETWEEN ? AND ? ORDER BY date", (lo, hi)):
        if _same_team(home, r["home"]) and _same_team(away, r["away"]):
            return dict(r)
    return None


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


# ---- basketball: the same site, its own table. There is no App model or bookmaker line for basketball yet,
# so this is Vitibet's opinion alone, graded against the final scores the site itself shows. ----
BASKET_URL = "https://www.vitibet.com/index.php?clanek=quicktips&sekce=basket&lang=en"
BASKET_SCHEMA = """
CREATE TABLE IF NOT EXISTS viti_bb (
    date TEXT, time TEXT, league TEXT, home TEXT, away TEXT, fid TEXT,
    idx REAL, p1 REAL, px REAL, p2 REAL, tip TEXT, pts_h INTEGER, pts_a INTEGER,
    final_h INTEGER, final_a INTEGER, saved_at TEXT,
    UNIQUE(date, home, away)
);
"""


def parse_basket(html):
    """Basketball games that are still to be played (with a tip) or just finished (with the final score). Live games are skipped."""
    out, league = [], ""
    for m in re.finditer(r"class='league-title'>([^<]*)<|class='livescore-match-row'(.*?)</a>", html, re.S):
        if m.group(1) is not None:
            league = _text(m.group(1))
            continue
        b = m.group(2)
        status = re.search(r"data-status='(\w+)'", b)
        if not status or status.group(1) not in ("scheduled", "finished") or "idx-val" not in b:
            continue
        names = re.findall(r"class='livescore-team-name'>([^<]*)<", b)
        when = re.search(r"data-time='(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d)", b)
        idx = re.search(r"idx-val'>([+-]?[\d.]+)<", b)
        pct = re.findall(r"<div class='prob-val'>(\d+)%</div>", b)
        circle = re.search(r"tip-indicator-circle'[^>]*>([^<]+)<", b)
        pts = re.findall(r"livescore-score-line'[^>]*>(\d+)<", b)
        fin = re.findall(r"act-score-line text-ft'>(\d+)<", b) if status.group(1) == "finished" else []
        fid = re.search(r"data-fid='(\d+)'", b)
        if len(names) != 2 or not when or len(pct) != 3:
            continue
        out.append({"date": when.group(1), "time": kickoff.to_phone(when.group(1), when.group(2), "cet"), "league": league, "home": _text(names[0]), "away": _text(names[1]),
                    "fid": fid.group(1) if fid else "", "idx": float(idx.group(1)) if idx else None,
                    "p1": int(pct[0]) / 100, "px": int(pct[1]) / 100, "p2": int(pct[2]) / 100,
                    "tip": circle.group(1).strip() if circle else None,
                    "pts": (int(pts[0]), int(pts[1])) if len(pts) >= 2 else None,
                    "final": (int(fin[0]), int(fin[1])) if len(fin) == 2 else None})
    return out


def run_basket(conn, fetch):
    try:
        html = fetch(BASKET_URL, headers={"User-Agent": "ProofPick (personal use; fetched only when the user presses Refresh)"})
    except Exception as err:
        return [], "failed", [f"{BASKET_URL}: {err}"]
    rows = parse_basket(html)
    return rows, f"{sum(1 for r in rows if r['final'] is None)} basketball tips, {sum(1 for r in rows if r['final'] is not None)} finished games", []


def save_basket(conn, rows, now=""):
    """A tip is saved only while the game is still to be played. A finished row only adds the final score to a tip we already hold,
    so a tip first seen after the game is never counted."""
    for r in rows:
        if r["final"] is None:
            pts = r["pts"] or (None, None)
            cur = conn.execute("UPDATE viti_bb SET time=?, idx=?, p1=?, px=?, p2=?, tip=?, pts_h=?, pts_a=?, saved_at=? "
                               "WHERE date=? AND home=? AND away=? AND final_h IS NULL",
                               (r["time"], r["idx"], r["p1"], r["px"], r["p2"], r["tip"], pts[0], pts[1], now, r["date"], r["home"], r["away"]))
            if not cur.rowcount:
                conn.execute("INSERT OR IGNORE INTO viti_bb (date,time,league,home,away,fid,idx,p1,px,p2,tip,pts_h,pts_a,saved_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                             (r["date"], r["time"], r["league"], r["home"], r["away"], r["fid"], r["idx"], r["p1"], r["px"], r["p2"], r["tip"], pts[0], pts[1], now))
        else:
            conn.execute("UPDATE viti_bb SET final_h=?, final_a=? WHERE date=? AND home=? AND away=?",
                         (r["final"][0], r["final"][1], r["date"], r["home"], r["away"]))
    conn.commit()


def graded_basket(conn):
    out = []
    for t in conn.execute("SELECT * FROM viti_bb ORDER BY date DESC, time DESC, home").fetchall():
        t = dict(t)
        t["final"] = (t["final_h"], t["final_a"]) if t["final_h"] is not None else None
        t["result"] = None if t["final"] is None else ("h" if t["final_h"] > t["final_a"] else "a" if t["final_h"] < t["final_a"] else "d")
        t["pick_hit"] = None if t["result"] is None else top_pick(t) == t["result"]
        t["margin_err"] = None if t["final"] is None or t["pts_h"] is None else abs((t["pts_h"] - t["pts_a"]) - (t["final_h"] - t["final_a"]))
        out.append(t)
    return out


def summary_basket(items):
    done = [t for t in items if t["pick_hit"] is not None]
    errs = [t["margin_err"] for t in items if t["margin_err"] is not None]
    return {"pick": (sum(t["pick_hit"] for t in done), len(done)), "margin": (sum(errs) / len(errs)) if errs else None}

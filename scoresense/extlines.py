"""Other sites' opinions on a game, kept as "market" lines, and the blend into ONE final market line.
Each outside line (a site's win/draw/win odds with the margin taken out) is saved when fetched. A source only gets a say once enough of its games
have finished to show how accurate it really is next to the main bookmaker line; its weight then follows that accuracy. Until then it is recorded
and graded but not used. The blend is a weighted geometric mean (log-pool) renormalised to sum to 1."""
import json
import math
from scoresense.feedback import _ll
from datetime import date, datetime, timedelta

from scoresense import bball
from scoresense.backtest import shin

SCHEMA = """
CREATE TABLE IF NOT EXISTS ext_lines (
    source TEXT, date TEXT, home TEXT, away TEXT, p_h REAL, p_d REAL, p_a REAL, fetched TEXT,
    UNIQUE(source, date, home, away)
);
CREATE TABLE IF NOT EXISTS line_hist (
    source TEXT, date TEXT, home TEXT, away TEXT, p_h REAL, p_d REAL, p_a REAL, fetched TEXT
);
CREATE INDEX IF NOT EXISTS line_hist_ix ON line_hist (source, date, home, away);
CREATE INDEX IF NOT EXISTS line_hist_game ON line_hist (date, home, away);
"""
SPLIT = 0.08           # sources are "split" on a game when their chances for the favourite are this far apart
MIN_GAMES = 150        # a source must have this many finished, graded games before it counts
SHARPNESS = 30.0       # how fast the weight falls as a source's log-loss gets worse than the main line's
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 12) ProofPick/1.0", "Accept": "application/json"}
SOFA = "https://api.sofascore.com/api/v1"


NEW_COLS = (("ts", "TEXT"), ("kickoff", "TEXT"), ("o_h", "REAL"), ("o_d", "REAL"), ("o_a", "REAL"), ("seen", "TEXT"))      # added later: old rows keep NULLs


def ensure(conn):
    conn.executescript(SCHEMA)
    have = {r[1] for r in conn.execute("PRAGMA table_info(line_hist)")}
    for name, kind in NEW_COLS:
        if name not in have:
            conn.execute(f"ALTER TABLE line_hist ADD COLUMN {name} {kind}")


def now_ts():
    return datetime.now().isoformat(timespec="minutes")


def dec(v):
    """'5/2' -> 3.5, '2.10' -> 2.1, junk -> None."""
    try:
        s = str(v).strip()
        if "/" in s:
            a, b = s.split("/")
            return 1 + float(a) / float(b)
        x = float(s)
        return x if x > 1 else None
    except Exception:
        return None


def parse_sofa_events(text):
    """[(event id, home, away, kickoff unix)] from a scheduled-events answer."""
    out = []
    for e in (json.loads(text).get("events") or []):
        try:
            st = (e.get("status") or {}).get("type", "")
            if st not in ("notstarted", ""):       # in-play prices are not pre-match prices: never keep them
                continue
            out.append((e["id"], e["homeTeam"]["name"], e["awayTeam"]["name"], e.get("startTimestamp")))
        except (KeyError, TypeError):
            continue
    return out


def parse_sofa_odds(text):
    """Decimal (home, draw, away) from an event's odds answer: the 'Full time' market, choices 1 / X / 2."""
    for m in (json.loads(text).get("markets") or []):
        if str(m.get("marketName", "")).lower() not in ("full time", "1x2"):
            continue
        got = {}
        for ch in m.get("choices") or []:
            v = dec(ch.get("fractionalValue", ch.get("decimalValue")))
            if v:
                got[str(ch.get("name"))] = v
        if all(k in got for k in ("1", "X", "2")):
            return got["1"], got["X"], got["2"]
    return None


def match_team(name, teams):
    """Our spelling of a site's team name: exact tokens, a known alias, or one name that contains the other (Arsenal FC / Arsenal)."""
    hit = bball.find_team(name, teams)
    if hit:
        return hit
    drop = {"fc", "afc", "cf", "sc", "ac", "as", "ssc", "us", "club", "de", "the"}
    tok = {t for t in bball._tokens(name) if t not in drop}
    if not tok:
        return None
    cand = [t for t in teams if (lambda u: u and (tok <= u or u <= tok))({x for x in bball._tokens(t) if x not in drop})]
    return cand[0] if len(cand) == 1 else None


def record_odds(conn, source, day, home, away, oh, od, oa, fetched=None):
    """Keep one site's own price for a game as its own line (so each source is graded separately). Never raises: this is bookkeeping."""
    try:
        if oh and od and oa and min(oh, od, oa) > 1:
            ensure(conn)
            save_line(conn, source, day, home, away, (oh, od, oa), fetched or date.today().isoformat())
    except Exception:
        pass


def record_probs(conn, source, day, home, away, ph, pd_, pa, fetched=None):
    """Same for a source that gives chances, not odds (Vitibet)."""
    try:
        if ph and pd_ and pa:
            t = ph + pd_ + pa
            ensure(conn)
            conn.execute("INSERT OR REPLACE INTO ext_lines VALUES (?,?,?,?,?,?,?,?)", (source, day, home, away, ph / t, pd_ / t, pa / t, fetched or date.today().isoformat()))
            _hist(conn, source, day, home, away, ph / t, pd_ / t, pa / t, fetched or date.today().isoformat())
    except Exception:
        pass


def save_line(conn, source, day, home, away, odds, fetched):
    ph, pd_, pa = shin(*odds)
    conn.execute("INSERT OR REPLACE INTO ext_lines VALUES (?,?,?,?,?,?,?,?)", (source, day, home, away, ph, pd_, pa, fetched))
    _hist(conn, source, day, home, away, ph, pd_, pa, fetched, odds)


def _hist(conn, source, day, home, away, ph, pd_, pa, fetched, odds=None):
    """Keep every price a source has shown for a game, with the time it was seen, how long before kick-off, and the decimal odds when there are
    any. A price that has not moved is not stored again: the row's 'seen' time is moved forward instead, so history stays small but nothing is lost.
    Rows are never deleted or changed otherwise."""
    ensure(conn)
    ts = now_ts()
    last = conn.execute("SELECT rowid, p_h, p_d, p_a, o_h, o_d, o_a FROM line_hist WHERE source=? AND date=? AND home=? AND away=? ORDER BY rowid DESC LIMIT 1",
                        (source, day, home, away)).fetchone()
    if last:
        same = max(abs(last[1] - ph), abs(last[2] - pd_), abs(last[3] - pa)) < 0.003
        if odds and last[4]:
            same = same and max(abs(last[4] - odds[0]), abs(last[5] - odds[1]), abs(last[6] - odds[2])) < 0.02
        if same:
            conn.execute("UPDATE line_hist SET seen=? WHERE rowid=?", (ts, last[0]))
            return
    fx = conn.execute("SELECT time FROM fixtures WHERE date=? AND home=? AND away=?", (day, home, away)).fetchone()
    kick = f"{day}T{fx[0]}" if fx and fx[0] else None
    o = tuple(odds) if odds else (None, None, None)
    conn.execute("INSERT INTO line_hist (source, date, home, away, p_h, p_d, p_a, fetched, ts, kickoff, o_h, o_d, o_a, seen) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (source, day, home, away, ph, pd_, pa, fetched, ts, kick, *o, ts))


def run_sofascore(conn, fetch, today, days=3, max_odds_calls=120):
    """Sofascore's (unofficial) public JSON for the next few days, matched to games we already list. Returns (lines saved, status, errors)."""
    ensure(conn)
    saved, calls, errs, seen = 0, 0, [], 0
    for k in range(days):
        day = (date.fromisoformat(today) + timedelta(days=k)).isoformat()
        fx = conn.execute("SELECT home, away FROM fixtures WHERE date=?", (day,)).fetchall()
        if not fx:
            continue
        try:
            events = parse_sofa_events(fetch(f"{SOFA}/sport/football/scheduled-events/{day}", headers=UA))
        except Exception as e:
            errs.append(f"Sofascore {day}: {e}")
            continue
        seen += len(events)
        hs, as_ = {r["home"] for r in fx}, {r["away"] for r in fx}
        for eid, h, a, _ in events:
            ch, ca = match_team(h, hs), match_team(a, as_)
            if not (ch and ca) or not conn.execute("SELECT 1 FROM fixtures WHERE date=? AND home=? AND away=?", (day, ch, ca)).fetchone():
                continue
            if calls >= max_odds_calls:
                break
            calls += 1
            try:
                odds = parse_sofa_odds(fetch(f"{SOFA}/event/{eid}/odds/1/all", headers=UA))
            except Exception as e:
                errs.append(f"Sofascore odds {h} v {a}: {e}")
                if len(errs) > 5:
                    return saved, f"{saved} lines saved, stopped after repeated errors", errs[:5]
                continue
            if odds:
                save_line(conn, "sofascore", day, ch, ca, odds, today)
                saved += 1
    conn.commit()
    return saved, f"{saved} Sofascore lines saved ({seen} games seen, {calls} odds calls)", errs[:5]


def scoreboard(conn):
    """Per source: finished games that have both its line and the main bookmaker line, each one's log-loss, and the weight that earns."""
    ensure(conn)
    out = {}
    rows = conn.execute("SELECT e.source, e.p_h, e.p_d, e.p_a, x.hg, x.ag, x.odds_h, x.odds_d, x.odds_a, x.odds_src FROM ext_lines e "
                        "JOIN matches x ON x.home=e.home AND x.away=e.away AND x.date BETWEEN date(e.date,'-1 day') AND date(e.date,'+1 day') "
                        "WHERE x.hg IS NOT NULL").fetchall()
    acc = {}
    for r in rows:
        res = 0 if r["hg"] > r["ag"] else 1 if r["hg"] == r["ag"] else 2
        a = acc.setdefault(r["source"], {"n": 0, "src": 0.0, "main": 0.0, "nm": 0})
        a["n"] += 1
        a["src"] += _ll((r["p_h"], r["p_d"], r["p_a"]), res)
        if r["odds_h"] and r["odds_d"] and r["odds_a"] and r["odds_src"] != "saved:" + r["source"]:       # a source is never judged against its own price
            a["nm"] += 1
            a["main"] += _ll(shin(r["odds_h"], r["odds_d"], r["odds_a"]), res)
    for src, a in acc.items():
        ll = a["src"] / a["n"]
        main = a["main"] / a["nm"] if a["nm"] else None
        if a["n"] < MIN_GAMES:
            w = 0.0
        elif main is None:
            w = 0.5                      # no main line to compare with: a modest say
        else:
            w = max(0.0, min(1.0, math.exp(-SHARPNESS * (ll - main))))
        out[src] = {"n": a["n"], "ll": ll, "main_ll": main, "weight": w}
    return out


NOT_POOLED = ("vitibet", "football-data", "sharp price")      # Vitibet's tips are not prices, football-data is the main line again, and the SportyBet page's sharp price is kept for the app model: none may pull the market line


def pooled(conn, day, home, away, main, weights):
    """The final market line: the main bookmaker line (weight 1) pooled with every proven outside line. main is (h, d, a) or None.
    Returns (h, d, a) or None when there is nothing to base a market line on."""
    parts = [(1.0, main)] if main and main[0] is not None else []
    for src, sc in weights.items():
        if sc["weight"] <= 0 or src in NOT_POOLED:
            continue
        r = conn.execute("SELECT p_h, p_d, p_a FROM ext_lines WHERE source=? AND date=? AND home=? AND away=?", (src, day, home, away)).fetchone()
        if r:
            parts.append((sc["weight"], (r[0], r[1], r[2])))
    if not parts or (len(parts) == 1 and parts[0][1] is main):
        return main if main and main[0] is not None else None
    tw = sum(w for w, _ in parts)
    logs = [sum(w * math.log(max(p[k], 1e-9)) for w, p in parts) / tw for k in range(3)]
    z = sum(math.exp(x) for x in logs)
    return tuple(math.exp(x) / z for x in logs)


def disagreement(conn, day, home, away, main):
    """How much the sources differ on one game. main is the main bookmaker (h, d, a) or None. Returns None with fewer than two lines, else
    {"n": lines, "fav": 0/1/2, "spread": highest minus lowest chance for the favourite, "split": spread >= SPLIT,
     "outlier": (source, its chance, gap to the others' middle) or None}. Only chances; nothing here says which source is right."""
    lines = {}
    if main and main[0] is not None:
        lines["bookmaker"] = tuple(main)
    try:
        for r in conn.execute("SELECT source, p_h, p_d, p_a FROM ext_lines WHERE date=? AND home=? AND away=?", (day, home, away)):
            lines[r[0]] = (r[1], r[2], r[3])
    except Exception:
        return None
    if len(lines) < 2:
        return None
    mean = [sum(v[k] for v in lines.values()) / len(lines) for k in range(3)]
    fav = max(range(3), key=lambda k: mean[k])
    vals = {s: v[fav] for s, v in lines.items()}
    spread = max(vals.values()) - min(vals.values())
    out = None
    if len(vals) >= 3:
        srt = sorted(vals.values())
        mid = srt[len(srt) // 2]
        s, v = max(vals.items(), key=lambda kv: abs(kv[1] - mid))
        rest = [x for k, x in vals.items() if k != s]
        gap = v - sum(rest) / len(rest)
        if abs(gap) >= SPLIT * 0.75:
            out = (s, v, gap)
    return {"n": len(lines), "fav": fav, "spread": spread, "split": spread >= SPLIT, "outlier": out, "by": vals}


def movement(conn, day, home, away):
    """First and latest price a source showed for a game, when it moved: the biggest mover as
    {"source", "outcome" (0/1/2), "from", "to"}, else None."""
    best = None
    try:
        rows = conn.execute("SELECT source, p_h, p_d, p_a FROM line_hist WHERE date=? AND home=? AND away=? ORDER BY rowid", (day, home, away)).fetchall()
    except Exception:
        return None
    first, last = {}, {}
    for r in rows:
        first.setdefault(r[0], (r[1], r[2], r[3]))
        last[r[0]] = (r[1], r[2], r[3])
    for s, a in first.items():
        b = last[s]
        for k in range(3):
            if best is None or abs(b[k] - a[k]) > abs(best["to"] - best["from"]):
                best = {"source": s, "outcome": k, "from": a[k], "to": b[k]}
    return best if best and abs(best["to"] - best["from"]) >= 0.02 else None


def open_vs_close(conn):
    """Finished games that have both the opening and the closing bookmaker price: the log-loss of each and of their middle.
    Returns {"n", "open", "close", "mid"} (lower is better) or None when there are none."""
    try:
        rows = conn.execute("SELECT hg, ag, op_h, op_d, op_a, odds_h, odds_d, odds_a FROM matches WHERE hg IS NOT NULL AND op_h IS NOT NULL "
                            "AND odds_h IS NOT NULL AND op_d IS NOT NULL AND op_a IS NOT NULL AND odds_d IS NOT NULL AND odds_a IS NOT NULL").fetchall()
    except Exception:
        return None
    a = b = c = 0.0
    n = 0
    for r in rows:
        res = 0 if r["hg"] > r["ag"] else 1 if r["hg"] == r["ag"] else 2
        po, pc = shin(r["op_h"], r["op_d"], r["op_a"]), shin(r["odds_h"], r["odds_d"], r["odds_a"])
        pm = [(x + y) / 2 for x, y in zip(po, pc)]
        a += _ll(po, res)
        b += _ll(pc, res)
        c += _ll(pm, res)
        n += 1
    return {"n": n, "open": a / n, "close": b / n, "mid": c / n} if n else None


# ---- Odds tracker: opening, now, closing, movement, consensus, CLV ----
PREFER = ("pinnacle", "sharp price", "propline", "football-data", "oddsapi", "espn", "sofascore", "vitibet")      # the sharpest, then the broadest, shown first
CHECKPOINTS = ((24, "24 hours before"), (12, "12 hours before"), (1, "1 hour before"))


def _rows(conn, day, home, away, source):
    ensure(conn)
    return conn.execute("SELECT * FROM line_hist WHERE source=? AND date=? AND home=? AND away=? ORDER BY rowid", (source, day, home, away)).fetchall()


def _kick(rows):
    for r in rows:
        if r["kickoff"]:
            try:
                return datetime.fromisoformat(r["kickoff"])
            except ValueError:
                return None
    return None


def _price(r):
    return {"p": (r["p_h"], r["p_d"], r["p_a"]), "odds": (r["o_h"], r["o_d"], r["o_a"]) if r["o_h"] else None, "ts": r["ts"], "seen": r["seen"]}


def ladder(conn, day, home, away, source, now=None):
    """One source's price for a game at the usual checkpoints: opening, 24h / 12h / 1h before kick-off, now (or closing once kick-off has passed).
    A checkpoint shows the price that was in force then (the last one saved at or before it). Rows with no time (older data) only give opening and latest."""
    rows = _rows(conn, day, home, away, source)
    if not rows:
        return None
    now = now or datetime.now()
    kick = _kick(rows)
    out = [dict(label="Opening", **_price(rows[0]))]
    if kick:
        for hrs, label in CHECKPOINTS:
            at = kick - timedelta(hours=hrs)
            if at > now:
                continue
            inforce = [r for r in rows if r["ts"] and datetime.fromisoformat(r["ts"]) <= at]
            if inforce:
                out.append(dict(label=label, **_price(inforce[-1])))
        before = [r for r in rows if r["ts"] and datetime.fromisoformat(r["ts"]) <= kick]
        if kick <= now and before:
            out.append(dict(label="Closing", **_price(before[-1])))
            return {"source": source, "kickoff": kick, "rows": out, "closed": True}
    out.append(dict(label="Now", **_price(rows[-1])))
    return {"source": source, "kickoff": kick, "rows": out, "closed": False}


def _arrow(delta):
    return "shortening" if delta > 0.004 else "drifting" if delta < -0.004 else "steady"      # a bigger chance = a shorter price


def tracker(conn, day, home, away, now=None):
    """Everything the game card shows about price movement: a ladder per source (the sharpest first), each source's movement in chance points and
    shortening / drifting for home, draw and away, and the consensus movement across the sources that moved."""
    ensure(conn)
    srcs = [r[0] for r in conn.execute("SELECT DISTINCT source FROM line_hist WHERE date=? AND home=? AND away=?", (day, home, away))]
    srcs.sort(key=lambda s: PREFER.index(s) if s in PREFER else 99)
    ladders, moves = [], {}
    for s in srcs:
        lad = ladder(conn, day, home, away, s, now)
        if not lad:
            continue
        a, b = lad["rows"][0]["p"], lad["rows"][-1]["p"]
        d = tuple(b[k] - a[k] for k in range(3))
        moves[s] = {"delta": d, "word": tuple(_arrow(x) for x in d), "n": len(lad["rows"])}
        ladders.append(lad)
    cons = None
    moved = [m["delta"] for m in moves.values() if m["n"] >= 2]
    if moved:
        cd = tuple(sum(m[k] for m in moved) / len(moved) for k in range(3))
        cons = {"delta": cd, "word": tuple(_arrow(x) for x in cd), "sources": len(moved)}
    return {"ladders": ladders, "moves": moves, "consensus": cons} if ladders else None


def closing_price(conn, r):
    """The closing price (home, draw, away chances) of a finished game row from `matches`: football-data's closing odds, else the last saved Pinnacle
    / any source price before kick-off. r needs date, home, away and the match's odds columns. None when there is none."""
    if r["odds_h"] and r["odds_d"] and r["odds_a"]:
        return shin(r["odds_h"], r["odds_d"], r["odds_a"])
    for s in PREFER:
        lad = ladder(conn, r["date"], r["home"], r["away"], s, now=datetime.max)
        if lad and lad["closed"]:
            return lad["rows"][-1]["p"]
    return None


def fill_closing(conn, since):
    """Finished games of the ESPN leagues come with a score but no price, so no test could ever judge the app there. The last win/draw/win odds the app itself
    saw before kick-off are written onto the result (odds_src 'saved:<source>'). A price seen after kick-off is never used. Returns how many games were filled."""
    ensure(conn)
    n = 0
    for m in conn.execute("SELECT date, home, away FROM matches WHERE league LIKE 'EX:%' AND hg IS NOT NULL AND odds_h IS NULL AND date>=?", (since,)).fetchall():
        for s in PREFER:
            lad = ladder(conn, m["date"], m["home"], m["away"], s, now=datetime.max)
            odds = lad["rows"][-1]["odds"] if lad and lad["closed"] else None
            if odds and all(odds):
                conn.execute("UPDATE matches SET odds_h=?, odds_d=?, odds_a=?, odds_src=? WHERE date=? AND home=? AND away=?", (*odds, "saved:" + s, m["date"], m["home"], m["away"]))
                n += 1
                break
    conn.commit()
    return n


def clv(conn):
    """Closing line value of My model: on each finished game the outcome where My model differed most from the market at prediction time; did the
    market then move toward it by the close? Score = (close - market then) in chance points, signed so that moving toward My model is positive.
    Returns {"n", "mean", "ci", "hit"} (hit = share of games the market moved toward My model) or None."""
    try:
        rows = conn.execute("SELECT r.res, p.m_h, p.m_d, p.m_a, x.date, x.home, x.away, x.odds_h, x.odds_d, x.odds_a FROM pred_rev r "
                            "JOIN pred_market p ON p.date=r.date AND p.home=r.home AND p.away=r.away "
                            "JOIN matches x ON x.home=r.home AND x.away=r.away AND x.date BETWEEN date(r.date,'-1 day') AND date(r.date,'+1 day') "
                            "WHERE r.rev=1 AND x.hg IS NOT NULL AND p.m_h IS NOT NULL").fetchall()
    except Exception:
        return None
    d = []
    for r in rows:
        close = closing_price(conn, r)
        if not close:
            continue
        mine, then = json.loads(r["res"]), (r["m_h"], r["m_d"], r["m_a"])
        k = max(range(3), key=lambda i: abs(mine[i] - then[i]))
        if abs(mine[k] - then[k]) < 0.01:           # My model had no real opinion against the market here
            continue
        sign = 1.0 if mine[k] > then[k] else -1.0
        d.append(sign * (close[k] - then[k]))
    n = len(d)
    if not n:
        return None
    m = sum(d) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1)) if n > 1 else 0.0
    return {"n": n, "mean": m, "ci": 1.96 * sd / math.sqrt(n), "hit": sum(1 for x in d if x > 0) / n}


SHARP_GAP = 0.06         # Pinnacle and the average of the other bookmakers are normally within 2 points: further apart means one of them was misread or is old


def sharp(conn, day, home, away, main, today):
    """Pinnacle's chances for a game, to lead the market line, or None. It must have been seen today or yesterday and sit within SHARP_GAP of the main line."""
    ensure(conn)
    r = conn.execute("SELECT p_h, p_d, p_a, fetched FROM ext_lines WHERE source='pinnacle' AND date=? AND home=? AND away=?", (day, home, away)).fetchone()
    if not r or not r[3] or str(r[3])[:10] < (date.fromisoformat(str(today)) - timedelta(days=1)).isoformat():
        return None
    return (r[0], r[1], r[2]) if max(abs(a - b) for a, b in zip(r, main)) <= SHARP_GAP else None


def latest(conn, source, day, home, away):
    """The latest chances a source has shown for a game, or None."""
    ensure(conn)
    r = conn.execute("SELECT p_h, p_d, p_a FROM ext_lines WHERE source=? AND date=? AND home=? AND away=?", (source, day, home, away)).fetchone()
    return (r[0], r[1], r[2]) if r else None

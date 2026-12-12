"""Other sites' opinions on a game, kept as "market" lines, and the blend into ONE final market line.
Each outside line (a site's win/draw/win odds with the margin taken out) is saved when fetched. A source only gets a say once enough of its games
have finished to show how accurate it really is next to the main bookmaker line; its weight then follows that accuracy. Until then it is recorded
and graded but not used. The blend is a weighted geometric mean (log-pool) renormalised to sum to 1."""
import json
import math
from datetime import date, timedelta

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
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 12) ScoreSense/1.0", "Accept": "application/json"}
SOFA = "https://api.sofascore.com/api/v1"


def ensure(conn):
    conn.executescript(SCHEMA)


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
            if st in ("finished", "canceled", "postponed"):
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
    _hist(conn, source, day, home, away, ph, pd_, pa, fetched)


def _hist(conn, source, day, home, away, ph, pd_, pa, fetched):
    """Keep every price a source has shown for a game (only when it changed), so the opening and the closing price can both be graded."""
    last = conn.execute("SELECT p_h, p_d, p_a FROM line_hist WHERE source=? AND date=? AND home=? AND away=? ORDER BY rowid DESC LIMIT 1",
                        (source, day, home, away)).fetchone()
    if last and max(abs(last[0] - ph), abs(last[1] - pd_), abs(last[2] - pa)) < 0.003:
        return
    conn.execute("INSERT INTO line_hist VALUES (?,?,?,?,?,?,?,?)", (source, day, home, away, ph, pd_, pa, fetched))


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


def _ll(p, res):
    return -math.log(max(p[res], 1e-9))


def scoreboard(conn):
    """Per source: finished games that have both its line and the main bookmaker line, each one's log-loss, and the weight that earns."""
    ensure(conn)
    out = {}
    rows = conn.execute("SELECT e.source, e.p_h, e.p_d, e.p_a, x.hg, x.ag, x.odds_h, x.odds_d, x.odds_a FROM ext_lines e "
                        "JOIN matches x ON x.home=e.home AND x.away=e.away AND x.date BETWEEN date(e.date,'-1 day') AND date(e.date,'+1 day') "
                        "WHERE x.hg IS NOT NULL").fetchall()
    acc = {}
    for r in rows:
        res = 0 if r["hg"] > r["ag"] else 1 if r["hg"] == r["ag"] else 2
        a = acc.setdefault(r["source"], {"n": 0, "src": 0.0, "main": 0.0, "nm": 0})
        a["n"] += 1
        a["src"] += _ll((r["p_h"], r["p_d"], r["p_a"]), res)
        if r["odds_h"] and r["odds_d"] and r["odds_a"]:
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


def pooled(conn, day, home, away, main, weights):
    """The final market line: the main bookmaker line (weight 1) pooled with every proven outside line. main is (h, d, a) or None.
    Returns (h, d, a) or None when there is nothing to base a market line on."""
    parts = [(1.0, main)] if main and main[0] is not None else []
    for src, sc in weights.items():
        if sc["weight"] <= 0:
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

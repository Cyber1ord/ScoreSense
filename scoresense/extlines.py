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
"""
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
    except Exception:
        pass


def save_line(conn, source, day, home, away, odds, fetched):
    ph, pd_, pa = shin(*odds)
    conn.execute("INSERT OR REPLACE INTO ext_lines VALUES (?,?,?,?,?,?,?,?)", (source, day, home, away, ph, pd_, pa, fetched))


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

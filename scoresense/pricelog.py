"""Closing-line value: the one test of whether the prices you take are better than the market's own final price.

Every football leg you add to the slip, and every game the Value page flags, is saved with the price and the margin-free chance the market gave at that
moment. When the game has finished, the closing price (football-data's closing odds) is compared:
  * move = closing chance - chance when logged. Positive means the market later agreed with you (the price you took was too long).
  * edge = price taken x closing chance - 1. Positive means you took a price better than the final fair price.
Over a few hundred bets, an edge whose range stays above zero is evidence of a real advantage. Anything else is not."""
import math
from html import escape

from scoresense import extlines

SCHEMA = """
CREATE TABLE IF NOT EXISTS price_log (
    kind TEXT, date TEXT, home TEXT, away TEXT, sel TEXT, price REAL, fair_p REAL, bk TEXT DEFAULT '', logged_at TEXT DEFAULT '',
    UNIQUE(kind, date, home, away, sel)
);
"""
MIN_JUDGE = 100
SELECTION = {"Home win": "h", "Draw": "d", "Away win": "a", "Home or draw": "hd", "Draw or away": "da", "Home or away": "ha"}
NAME = {"leg": "Your slip legs", "value": "Value flags"}


def ensure(conn):
    conn.executescript(SCHEMA)


def _stamp():
    from datetime import datetime
    return datetime.now().isoformat(timespec="seconds")


def log_leg(conn, row, label):
    """A slip leg the closing price can judge (a win/draw/double chance on the result). The first record of the leg is kept."""
    sel = SELECTION.get(label)
    if not sel or any(row.get("m_" + k) is None for k in sel):
        return False
    ensure(conn)
    price = (row.get("odds") or {}).get(sel) if len(sel) == 1 else None
    cur = conn.execute("INSERT OR IGNORE INTO price_log (kind, date, home, away, sel, price, fair_p, logged_at) VALUES ('leg',?,?,?,?,?,?,?)",
                       (row["date"], row["home"], row["away"], label, price, sum(row["m_" + k] for k in sel), _stamp()))
    return bool(cur.rowcount)


def log_value(conn, flags):
    """Games the Value page flagged: the best price found, where, and the fair chance then. Each is saved the first time it is flagged."""
    ensure(conn)
    n = 0
    for f in flags:
        n += conn.execute("INSERT OR IGNORE INTO price_log (kind, date, home, away, sel, price, fair_p, bk, logged_at) VALUES ('value',?,?,?,?,?,?,?,?)",
                          (f["date"], f["home"], f["away"], f["sel"], f["price"], f["fair_p"], f.get("bk", ""), _stamp())).rowcount
    conn.commit()
    return n


def _ci(xs):
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return m, 1.96 * sd / math.sqrt(n)


def evaluate(conn):
    """{kind: {"n", "waiting", "mean_move", "move_ci", "moved_toward", "edge", "edge_ci", "edge_n"}} for the finished, priced games."""
    ensure(conn)
    out = {}
    for kind in ("leg", "value"):
        moves, edges, waiting = [], [], 0
        for r in conn.execute("SELECT * FROM price_log WHERE kind=?", (kind,)).fetchall():
            m = conn.execute("SELECT * FROM matches WHERE date=? AND home=? AND away=? AND hg IS NOT NULL", (r["date"], r["home"], r["away"])).fetchone()
            close = extlines.closing_price(conn, m) if m else None
            sel = SELECTION.get(r["sel"]) or {"Home win": "h"}.get(r["sel"])
            if not close or not sel:
                waiting += 1
                continue
            cp = sum(close["hda".index(k)] for k in sel)
            moves.append(cp - r["fair_p"])
            if r["price"]:
                edges.append(r["price"] * cp - 1.0)
        if not moves and not waiting:
            continue
        d = {"n": len(moves), "waiting": waiting, "mean_move": None, "move_ci": None, "moved_toward": sum(1 for x in moves if x > 0), "edge": None, "edge_ci": None, "edge_n": len(edges)}
        if moves:
            d["mean_move"], d["move_ci"] = _ci(moves)
        if edges:
            d["edge"], d["edge_ci"] = _ci(edges)
        out[kind] = d
    return out


def card(conn):
    head = "<div class='card'><h3>Do your prices beat the close?</h3>"
    ev = evaluate(conn)
    if not ev:
        return head + ("<p class='mut'>Nothing logged yet. Every football leg you add to the slip (a result or double chance) and every game on the Value page is saved with its price; "
                       "when the game finishes, its closing price shows here.</p></div>")
    trs = ""
    for kind, d in ev.items():
        if not d["n"]:
            trs += f"<tr><td>{NAME[kind]}</td><td colspan='4' class='mut'>no closing prices yet ({d['waiting']} waiting)</td></tr>"
            continue
        edge = f"<b>{d['edge'] * 100:+.1f}%</b> <span class='mut'>±{d['edge_ci'] * 100:.1f}</span>" if d["edge"] is not None else "<span class='mut'>no single-result price</span>"
        trs += (f"<tr><td>{NAME[kind]}</td><td>{d['n']}</td><td>{d['moved_toward']} of {d['n']}</td>"
                f"<td>{d['mean_move'] * 100:+.1f} <span class='mut'>±{d['move_ci'] * 100:.1f}</span></td><td>{edge}</td></tr>")
    total = sum(d["n"] for d in ev.values())
    verdict = ("Too few to judge: a real read needs about " + str(MIN_JUDGE) + f" finished bets (this is {total}).") if total < MIN_JUDGE else \
        "Edge counts only if its range (± shown) stays above zero."
    return (head + "<table class='pt'><tr><th></th><th>Bets</th><th>Market moved your way</th><th>Move (chance points)</th><th>Edge vs close</th></tr>" + trs + "</table>"
            "<p class='mut'>Move = how far the closing chance is above the chance when you took it. Edge = price taken x closing chance - 1: above zero means you beat the final fair price. "
            + escape(verdict) + "</p></div>")

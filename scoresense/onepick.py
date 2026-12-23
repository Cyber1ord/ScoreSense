"""Single pick: one game a day at odds of 2.00 or higher, the best-rated one, locked before kick-off and graded by itself.

The rule: the bookmakers' own chance is at least 40%, the best price is 2.00 or more and at least the fair price for that chance. The likeliest such win is the pick.
Replayed on past prices (2,899 daily picks, 36 leagues, lower divisions included): 48 in 100 won, giving back 104 per 100 staked at the best price around but 97 at the
usual price, with losing runs of up to 10. So the price matters as much as the pick, and the page says which price to refuse.

The app listens to its own record: when its picks win less often than it said, it lowers its chances by a share of the miss (more with more picks), which makes it
ask for better prices and skip more days. The miss is measured against the market's chance, not the already lowered one, so a lasting miss ends up fully corrected.
A lucky run never makes it bolder."""
import datetime as dt
import math
from html import escape

from scoresense import gradelog, kickoff, widgetfeed

SCHEMA = """
CREATE TABLE IF NOT EXISTS single_pick (
    day TEXT PRIMARY KEY, time TEXT, league TEXT, home TEXT, away TEXT, sel TEXT, chance REAL, market REAL, price REAL, usual REAL, bk TEXT, made_at TEXT, hg INTEGER, ag INTEGER
);
"""
MIN_PRICE, MIN_CHANCE = 2.00, 0.40
MAX_OVER = 1.30        # a price this far above the usual one is a mistake or a different game, not an offer
TRUST = 300            # the past test counts as this many picks beside the app's own record: picks that win 17 points less often than said move the chances 1.5 points after 30 picks, 4 after 100
NO_RESULT_DAYS = 7     # still no score a week later (some leagues' scores take days to arrive): postponed or called off, so not counted
PAST = {"won": 48, "best": 104, "usual": 97, "worst": 10}


def ensure(conn):
    conn.executescript(SCHEMA)


def fair(chance):
    """The lowest price worth taking for this chance, rounded up."""
    return math.ceil(100 / chance - 1e-9) / 100


def _team(p):
    return p["home"] if p["sel"] == "Home win" else p["away"]


def _qualifying(rows, day, now, shift):
    out = []
    for r in rows or []:
        k = widgetfeed._kick(r)
        if r["date"] != day or k is None or k <= now or not r.get("markets") or r.get("unseen"):      # no kick-off time, started, or teams with no results to grade it by
            continue
        for key, sel in (("h", "Home win"), ("a", "Away win")):
            p, (price, bk), usual = r.get("m_" + key), (r.get("best") or {}).get(key) or (None, ""), (r.get("odds") or {}).get(key)
            if not p or not price or not usual or price / usual > MAX_OVER:
                continue
            said = p + shift
            if said >= MIN_CHANCE and price >= max(MIN_PRICE, fair(said)):
                out.append((said, p, price, usual, bk, sel, r))
    return sorted(out, key=lambda x: (-x[0], -x[2], x[6]["home"]))


def choose(conn, rows, day, now=None):
    """Today's pick, or None when no game qualifies yet. The first one found is saved and never replaced."""
    ensure(conn)
    if not conn.execute("SELECT 1 FROM single_pick WHERE day=?", (day,)).fetchone():
        found = _qualifying(rows, day, kickoff.clock(day, now), correction(record(conn, day)))
        if found:
            said, p, price, usual, bk, sel, r = found[0]
            conn.execute("INSERT OR IGNORE INTO single_pick (day, time, league, home, away, sel, chance, market, price, usual, bk, made_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                         (day, r.get("time") or "", r.get("league") or "", r["home"], r["away"], sel, float(said), float(p), float(price), float(usual), bk, dt.datetime.now().isoformat(timespec="minutes")))
            conn.commit()
    r = conn.execute("SELECT * FROM single_pick WHERE day=?", (day,)).fetchone()
    return dict(r) if r else None


def _settle(conn):
    """Writes the final score beside each pick that has none yet, also when the result came in under another spelling or a day off. Each score is looked up until it is found, then kept."""
    from scoresense import pricecheck
    for p in conn.execute("SELECT day, home, away FROM single_pick WHERE hg IS NULL").fetchall():
        near = [dict(m) for m in conn.execute("SELECT home, away, hg, ag FROM matches WHERE hg IS NOT NULL AND date BETWEEN date(?,'-1 day') AND date(?,'+1 day')", (p["day"], p["day"]))]
        m = pricecheck.find_game(conn, near, p["home"], p["away"])
        if m:
            conn.execute("UPDATE single_pick SET hg=?, ag=? WHERE day=?", (m["hg"], m["ag"], p["day"]))
    conn.commit()


def record(conn, today):
    """Every pick with its result (newest first), and the totals: picks graded, won, the chance the app gave them, the market's, what 100 staked on each gave back
    at the best and at the usual price, the longest losing run, and the current run (minus = losses)."""
    ensure(conn)
    _settle(conn)
    picks, n, won, said, market, back, usual, run, worst, waiting = [], 0, 0, 0.0, 0.0, 0.0, 0.0, 0, 0, 0
    for r in conn.execute("SELECT * FROM single_pick ORDER BY day"):
        p = dict(r)
        p["score"] = "" if p["hg"] is None else f"{p['hg']}-{p['ag']}"
        if p["score"]:
            w = gradelog.leg_won(p["sel"], p["hg"], p["ag"])
            p["result"] = "won" if w else "lost"
            n, won, said, market = n + 1, won + w, said + p["chance"], market + p["market"]
            back, usual = back + w * p["price"], usual + w * p["usual"]
            run = max(run, 0) + 1 if w else min(run, 0) - 1
            worst = max(worst, -run)
        else:
            old = (dt.date.fromisoformat(today) - dt.date.fromisoformat(p["day"])).days > NO_RESULT_DAYS
            p["result"] = "no result" if old else "waiting"
            waiting += not old
        picks.append(p)
    return {"picks": picks[::-1], "n": n, "won": won, "said": said / n if n else None, "market": market / n if n else None, "back": 100 * back / n if n else None, "back_usual": 100 * usual / n if n else None,
            "run": run, "worst": worst, "waiting": waiting}


def correction(rec):
    """How far the app lowers its chances because of its own record (0 or less)."""
    return min(0.0, rec["n"] / (rec["n"] + TRUST) * (rec["won"] / rec["n"] - rec["market"])) if rec["n"] else 0.0


# ------------------------------------------------------------------------------------------------------------------------ page
def _pick_card(p, league_name):
    w = round(p["chance"] * 100)
    line = lambda a, b: f"<div style='display:flex;justify-content:space-between;gap:12px;margin-top:8px'><span class='mut'>{a}</span><span>{b}</span></div>"
    return ("<div class='card'><div style='display:flex;justify-content:space-between;align-items:baseline;gap:12px'>"
            f"<b style='font-size:18px'>{escape(_team(p))} to win</b><b class='pos' style='font-size:22px'>{p['price']:.2f}</b></div>"
            f"<div class='mut'>{escape(p['home'])} v {escape(p['away'])}<br>{escape(league_name(p['league']))} · {escape(p['time'])}</div>"
            "<div style='display:flex;height:30px;border-radius:8px;overflow:hidden;margin:14px 0 4px;font-size:13px;font-weight:700;text-align:center;line-height:30px'>"
            f"<div style='width:{w}%;background:var(--okbg);color:var(--ok)'>Wins {w}%</div><div style='flex:1;background:var(--nobg);color:var(--no)'>Loses {100 - w}%</div></div>"
            + line("Best price seen", f"{p['price']:.2f}" + (f" at {escape(p['bk'])}" if p["bk"] else "")) + line("Usual price", f"{p['usual']:.2f}")
            + line("Skip it if SportyBet pays under", f"<b>{fair(p['chance']):.2f}</b>")
            + f"<p class='mut' style='font-size:12px;margin-bottom:0'>Locked {escape(p['made_at'][11:16])}. It cannot change today, whatever happens.</p></div>")


def _tile(k, v, sub):
    return f"<div class='card' style='margin:0'><div class='mut' style='font-size:13px'>{k}</div><b style='font-size:22px'>{v}</b><div class='mut' style='font-size:12px'>{sub}</div></div>"


def _record_card(rec):
    head = "<div class='card'><h3>Its record</h3>"
    if not rec["picks"]:
        return head + "<p class='mut'>No picks yet. Each day's pick is saved here and marked won or lost when the final score comes in with Refresh data.</p></div>"
    word = {"won": "<b style='color:var(--ok)'>Won</b>", "lost": "<b style='color:var(--no)'>Lost</b>", "waiting": "<span class='mut'>Waiting</span>", "no result": "<span class='mut'>No result</span>"}
    out = head
    if rec["n"]:
        out += (f"<p><b class='big'>{rec['won']} of {rec['n']}</b> won ({rec['won'] / rec['n'] * 100:.0f}%). The app expected {rec['said'] * 100:.0f}%.</p>"
                f"<p>For every 100 staked it gave back <b>{rec['back']:.0f}</b> at the best price seen, or {rec['back_usual']:.0f} at the usual price. Longest losing run: {rec['worst']}.</p>")
    cut = correction(rec)
    out += "<p class='mut'>" + (f"The app has lowered its chances by {-cut * 100:.1f} points because its picks won less often than it said."
                                if cut <= -0.0005 else "The app checks this record before every pick. If its picks win less often than it says, it lowers its chances and skips more days.")
    out += (" Under 100 picks, luck still decides most of this." if rec["n"] < gradelog.MIN_JUDGE else "") + "</p>"
    trs = "".join(f"<tr><td style='text-align:left'><b>{escape(_team(p))}</b><br><span class='mut' style='font-size:12px'>{escape(p['day'][8:10])}/{escape(p['day'][5:7])} · {escape(p['home'])} v {escape(p['away'])}</span></td>"
                  f"<td>{p['chance'] * 100:.0f}%</td><td>{p['price']:.2f}</td><td>{word[p['result']]}<br><span class='mut' style='font-size:12px'>{p['score']}</span></td></tr>" for p in rec["picks"][:60])
    return out + f"<table class='pt'><tr><th style='text-align:left'>Pick</th><th>Chance</th><th>Price</th><th>Result</th></tr>{trs}</table></div>"


def render(conn, rows, day, now=None, league_name=str):
    """rows = today's match list, or None while the app still holds an older one: then nothing is picked from it."""
    p = choose(conn, rows, day, now)
    rec = record(conn, day)
    if p:
        body = _pick_card(p, league_name)
    elif rows is None:
        body = "<div class='card'><h3>Today's games are not in yet</h3><p class='mut'>Press Refresh football to load them. The pick is made from today's prices only.</p></div>"
    else:
        clock = kickoff.clock(day, now)
        left = [r for r in rows or [] if r["date"] == day and (widgetfeed._kick(r) or clock) > clock]
        priced = sum(bool(r.get("best")) for r in left)
        body = (f"<div class='card'><h3>No pick today</h3><p class='mut'>{len(left)} game{'' if len(left) == 1 else 's'} still to start, {priced} with prices from several bookmakers. "
                f"None pays 2.00 or more and beats its fair price. That is normal: in the main leagues the past test found a pick on about 2 days a week, mostly Saturday and Sunday. "
                f"New prices are checked each time you press Refresh.</p></div>")
    past = ("<div style='display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:14px 0'>"
            + _tile("Past test", f"{PAST['won']} in 100", "picks won") + _tile("Worst run", f"{PAST['worst']} losses", "in a row")
            + _tile("Best price", PAST["best"], "back per 100 staked") + _tile("Usual price", PAST["usual"], "back per 100 staked") + "</div>")
    return ("<h1><i>Single</i> pick, 2.00 or higher</h1><p class='sub'>One football game a day at most, all leagues. It loses about as often as it wins, so keep every stake the same.</p>"
            + body + past + _record_card(rec))

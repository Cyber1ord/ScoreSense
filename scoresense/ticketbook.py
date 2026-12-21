"""Ticket totals: what was staked on every ticket, what came back, and the profit, from the stakes the user types in."""
import math

BUCKETS = (("1-4 games", 1, 4), ("5-9 games", 5, 9), ("10+ games", 10, 999))


def set_stake(conn, ticket, stake):
    """Saves what was staked on a ticket. An empty or zero stake clears it. Returns False for text that is not a positive number."""
    t = str(ticket or "").strip()
    raw = str(stake or "").replace(",", "").strip()
    if not t:
        return False
    if raw == "":
        conn.execute("DELETE FROM ticket_stakes WHERE ticket=?", (t,))
        return True
    try:
        v = float(raw)
    except ValueError:
        return False
    if not math.isfinite(v) or v < 0 or v > 1e9:
        return False
    if v == 0:
        conn.execute("DELETE FROM ticket_stakes WHERE ticket=?", (t,))
    else:
        conn.execute("INSERT OR REPLACE INTO ticket_stakes (ticket, stake) VALUES (?, ?)", (t, v))
    return True


def fill_stake(conn, stake):
    """The same stake on every ticket that has none yet. Returns how many tickets it went to."""
    try:
        v = float(str(stake or "").replace(",", "").strip())
    except ValueError:
        return 0
    if not math.isfinite(v) or v <= 0 or v > 1e9:
        return 0
    n = 0
    for t in tickets(conn):
        if t["stake"] is None:
            conn.execute("INSERT OR REPLACE INTO ticket_stakes (ticket, stake) VALUES (?, ?)", (t["ticket"], v))
            n += 1
    return n


def tickets(conn):
    """Every full ticket (not a partial copy, not the catch-all slip): its legs, the price it pays (void legs drop out), whether it won, lost or is open, and its stake, return and profit."""
    stakes = {r[0]: r[1] for r in conn.execute("SELECT ticket, stake FROM ticket_stakes")}
    acc = {}
    for r in conn.execute("SELECT ticket, placed, odds, result FROM my_picks WHERE partial=0 AND ticket<>'my-slip' ORDER BY rowid"):
        t = acc.setdefault(r["ticket"], {"ticket": r["ticket"], "placed": r["placed"] or "", "legs": 0, "odds": 1.0, "lost": 0, "open": 0, "won_legs": 0})
        t["legs"] += 1
        res = r["result"]
        if res == "Void":
            continue
        t["odds"] *= (r["odds"] or 1.0)
        t["lost"] += res == "Lost"
        t["open"] += res not in ("Won", "Lost")
        t["won_legs"] += res == "Won"
    out = []
    for t in acc.values():
        t["status"] = "lost" if t["lost"] else "open" if t["open"] else "won"
        t["stake"] = stakes.get(t["ticket"])
        if t["stake"] is not None and t["status"] != "open":
            t["back"] = t["stake"] * t["odds"] if t["status"] == "won" else 0.0
            t["profit"] = t["back"] - t["stake"]
        else:
            t["back"] = t["profit"] = None
        out.append(t)
    return out


def summary(conn):
    """The totals over every settled ticket with a stake, the win rate by ticket length, and the profit in units if each settled ticket had had a stake of 1."""
    ts = tickets(conn)
    done = [t for t in ts if t["status"] != "open"]
    staked = [t for t in done if t["stake"] is not None]
    s = sum(t["stake"] for t in staked)
    back = sum(t["back"] for t in staked)
    lengths = []
    for label, lo, hi in BUCKETS:
        g = [t for t in done if lo <= t["legs"] <= hi]
        lengths.append({"label": label, "tickets": len(g), "won": sum(t["status"] == "won" for t in g),
                        "flat": sum((t["odds"] - 1) if t["status"] == "won" else -1 for t in g)})
    return {"tickets": len(ts), "settled": len(done), "open": len(ts) - len(done), "won": sum(t["status"] == "won" for t in done),
            "staked_n": len(staked), "unstaked": len(done) - len(staked), "staked": s, "back": back, "profit": back - s,
            "roi": ((back - s) / s) if s else None, "lengths": lengths,
            "flat": sum((t["odds"] - 1) if t["status"] == "won" else -1 for t in done)}

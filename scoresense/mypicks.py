"""My Picks: the user's own slips, how often each kind of pick really wins, and what a ticket's real chance is."""
import re
SCHEMA = """
CREATE TABLE IF NOT EXISTS my_picks (
    ticket TEXT, placed TEXT, kick TEXT, home TEXT, away TEXT, market TEXT, pick TEXT,
    odds REAL, score TEXT, result TEXT DEFAULT 'Pending', partial INTEGER DEFAULT 0, model_p REAL
);
CREATE UNIQUE INDEX IF NOT EXISTS my_picks_uq ON my_picks(ticket, home, away, market, pick);
CREATE TABLE IF NOT EXISTS ticket_stakes (ticket TEXT PRIMARY KEY, stake REAL);
"""
RESULTS = ("Won", "Lost", "Void", "Pending")
F_RESULT, F_TEAM, F_O15, F_BH, F_OTHER = ("Result (1X2 / double chance)", "Team to score (over 0.5)", "Over 1.5 goals",
                                          "Both halves under 1.5: No", "Other")
FAMILY = {"Win/Draw/Win": F_RESULT, "Win with 1UP": F_RESULT, "Win with 2UP": F_RESULT, "Double chance": F_RESULT,
          "Double chance 1UP": F_RESULT, "Team over 0.5": F_TEAM, "Over 1.5": F_O15, "Over 1.5 early goals": F_O15,
          "Both halves under 1.5": F_BH}
BUCKETS = [("1-4 picks", 1, 4), ("5-6 picks", 5, 6), ("7-9 picks", 7, 9), ("10+ picks", 10, 99)]


def migrate(conn):
    """Older databases get the column that holds the chance My model gave a leg when it was added."""
    if "model_p" not in [r[1] for r in conn.execute("PRAGMA table_info(my_picks)")]:
        conn.execute("ALTER TABLE my_picks ADD COLUMN model_p REAL")


def family(market):
    return FAMILY.get(market, F_OTHER)


def seed(conn):
    """Put the slips read from the screenshots into the table, once. Later deletes stay deleted."""
    if conn.execute("SELECT 1 FROM settings WHERE key='mypicks_seeded'").fetchone():
        return
    from scoresense.mypicks_seed import ROWS
    conn.executemany("INSERT OR IGNORE INTO my_picks (ticket,placed,kick,home,away,market,pick,odds,score,result,partial) VALUES (?,?,?,?,?,?,?,?,?,?,?)", ROWS)
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('mypicks_seeded', '1')")


def market_stats(conn):
    """Per kind of pick: settled picks, hits, real hit rate, and the rate the odds alone would suggest."""
    acc = {}
    for r in conn.execute("SELECT market, odds, result FROM my_picks WHERE result IN ('Won','Lost')"):
        a = acc.setdefault(family(r["market"]), [0, 0, 0.0])
        a[0] += 1
        a[1] += r["result"] == "Won"
        a[2] += 1.0 / r["odds"] if r["odds"] else 0.0
    out = [{"family": k, "picks": n, "hits": h, "rate": h / n, "implied": s / n} for k, (n, h, s) in acc.items()]
    return sorted(out, key=lambda x: -x["picks"])


def tickets(conn):
    """Full tickets only (partial ones are missing legs): legs, settled legs, hits and whether the whole ticket won."""
    acc = {}
    for r in conn.execute("SELECT ticket, result FROM my_picks WHERE partial=0 ORDER BY rowid"):
        t = acc.setdefault(r["ticket"], {"ticket": r["ticket"], "legs": 0, "settled": 0, "hits": 0, "lost": 0, "pending": 0})
        t["legs"] += 1
        t["settled"] += r["result"] in ("Won", "Lost")
        t["hits"] += r["result"] == "Won"
        t["lost"] += r["result"] == "Lost"
        t["pending"] += r["result"] == "Pending"
    for t in acc.values():
        t["won"] = t["lost"] == 0 and t["pending"] == 0
    return list(acc.values())


def length_table(conn):
    out = []
    ts = tickets(conn)
    for label, lo, hi in BUCKETS:
        grp = [t for t in ts if lo <= t["legs"] <= hi and t["pending"] == 0]
        settled = sum(t["settled"] for t in grp)
        out.append({"label": label, "tickets": len(grp), "won": sum(t["won"] for t in grp),
                    "leg_rate": (sum(t["hits"] for t in grp) / settled) if settled else None})
    return out


def overall_rate(conn):
    n, h = conn.execute("SELECT COUNT(*), COALESCE(SUM(result='Won'),0) FROM my_picks WHERE result IN ('Won','Lost')").fetchone()
    return (h / n) if n else None


def chance_all_win(rate, legs):
    return rate ** legs


def parse_lines(text):
    """One pick per line: Home v Away | Market | Pick | Odds. Returns (legs as (home, away, market, pick, odds), lines that could not be read)."""
    legs, bad = [], []
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split("|")]
        try:
            teams = parts[0].replace(" - ", " v ").split(" v ")
            home, away = teams[0].strip(), teams[1].strip()
            odds = float(parts[3].replace(",", "."))
            market, pick = parts[1], parts[2]
            if len(parts) != 4 or not (home and away and market and pick) or odds <= 1 or len(teams) != 2:
                raise ValueError
        except (IndexError, ValueError):
            bad.append(line.strip())
            continue
        legs.append((home, away, market, pick, odds))
    return legs, bad


def add_slip(conn, ticket, placed, text, chance_fn=None, detail=False):
    """Adds the legs. chance_fn(home, away, market, pick) gives the chance My model had for a leg, kept so the app can learn from the result.
    Returns (picks added, lines that could not be read); with detail=True also the number of legs found, so repeats can be told apart."""
    legs, bad, given, results, kicks = [], [], [], [], []
    for line in (text or "").splitlines():       # after the price a line may carry the My model chance it was picked from (82%) and/or the result (Won / Lost)
        parts = [p.strip() for p in line.split("|")]
        chance, result, kick = None, "Pending", None
        tail = parts[4:]
        for extra in tail:
            if re.fullmatch(r"\d{1,3}(?:[.,]\d+)?\s*%?", extra):
                v = float(extra.rstrip("% ").replace(",", ".")) / 100
                if not 0 < v < 1:           # 150% is not a chance: leave the line as it is so it is reported
                    tail = None
                    break
                chance = v
            elif re.fullmatch(r"kick \d{1,2}/\d{1,2} \d{1,2}:\d{2}", extra.lower()):
                kick = extra[5:].strip()
            elif extra.lower() in ("won", "lost"):
                result = extra.capitalize()
            else:
                tail = None
                break
        if tail:
            line = " | ".join(parts[:4])
        one, b = parse_lines(line)
        legs += one
        bad += b
        given += [chance] * len(one)
        results += [result] * len(one)
        kicks += [kick] * len(one)
    added = 0
    for (home, away, market, pick, odds), chance, result, kick in zip(legs, given, results, kicks):
        mp = chance if chance is not None else (chance_fn(home, away, market, pick) if chance_fn else None)
        cur = conn.execute("INSERT OR IGNORE INTO my_picks (ticket,placed,kick,home,away,market,pick,odds,score,result,partial,model_p) VALUES (?,?,?,?,?,?,?,?,?,?,0,?)",
                           (ticket, placed, kick or placed, home, away, market, pick, odds, "", result, mp))
        added += cur.rowcount
        if kick and " " in kick:        # adding the same slip again with times fills them in on legs that were saved with a date only
            conn.execute("UPDATE my_picks SET kick=? WHERE ticket=? AND home=? AND away=? AND market=? AND pick=? AND kick NOT LIKE '% %'",
                         (kick, ticket, home, away, market, pick))
    conn.commit()
    return (added, bad, len(legs)) if detail else (added, bad)


def set_result(conn, pick_id, result):
    if result not in RESULTS:
        return False
    conn.execute("UPDATE my_picks SET result=? WHERE rowid=?", (result, pick_id))
    conn.commit()
    return True

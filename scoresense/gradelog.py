"""Saves the confidence grade of every football leg put on the slip, grades the leg from the final score, and reports how often each grade won.
This is the check that the A to D grades mean something: A legs must win more often than B, B more than C. Nothing is assumed until it shows here."""
from html import escape

SCHEMA = """
CREATE TABLE IF NOT EXISTS grade_log (
    date TEXT, home TEXT, away TEXT, label TEXT, sport TEXT, chance REAL, letter TEXT, score REAL, added_at TEXT DEFAULT '',
    UNIQUE(date, home, away, label)
);
"""
MIN_JUDGE = 100        # graded legs before the table is called a verdict


def ensure(conn):
    conn.executescript(SCHEMA)


def leg_won(label, hg, ag):
    """True/False for the labels a final score settles, None for the ones it cannot (halves, 1UP, basketball lines)."""
    f = {"Home win": hg > ag, "Away win": ag > hg, "Home or draw": hg >= ag, "Draw or away": ag >= hg, "Home or away": hg != ag,
         "Home team to score": hg >= 1, "Away team to score": ag >= 1, "Over 1.5 goals": hg + ag >= 2}
    return f.get(label)


def log(conn, day, home, away, label, sport, chance, letter, score):
    """Saves one leg's grade the first time it is added; adding the same pick again keeps the first grade."""
    ensure(conn)
    conn.execute("INSERT OR IGNORE INTO grade_log (date, home, away, label, sport, chance, letter, score) VALUES (?,?,?,?,?,?,?,?)",
                 (day, home, away, label, sport, float(chance), letter, float(score)))


def _graded(conn):
    ensure(conn)
    out = []
    for r in conn.execute("SELECT g.label, g.chance, g.letter, m.hg, m.ag FROM grade_log g JOIN matches m ON m.home=g.home AND m.away=g.away AND m.date BETWEEN date(g.date,'-1 day') AND date(g.date,'+1 day') "
                          "WHERE g.sport='football' AND m.hg IS NOT NULL"):
        w = leg_won(r[0], r[3], r[4])
        if w is not None:
            out.append((r[2], r[1], w))
    return out


def table(conn):
    """{letter: {'n', 'won', 'p'}}: graded legs per grade, how many won, and the average chance My model gave them."""
    t = {}
    for letter, p, w in _graded(conn):
        x = t.setdefault(letter, {"n": 0, "won": 0, "p": 0.0})
        x["p"] = (x["p"] * x["n"] + p) / (x["n"] + 1)
        x["n"] += 1
        x["won"] += int(w)
    return t


def pending(conn):
    """Football legs saved whose result is not in yet."""
    ensure(conn)
    done = len(_graded(conn))
    total = conn.execute("SELECT COUNT(*) FROM grade_log WHERE sport='football' AND label IN "
                         "('Home win','Away win','Home or draw','Draw or away','Home or away','Home team to score','Away team to score','Over 1.5 goals')").fetchone()[0]
    return max(0, total - done)


def card(conn):
    t, wait = table(conn), pending(conn)
    head = "<div class='card'><h3>Do the grades hold up?</h3>"
    if not t:
        return (head + "<p class='mut'>No graded legs yet. Every football leg you put on the slip is saved with its grade and scored when the game finishes"
                + (f" ({wait} leg{'s' if wait != 1 else ''} waiting for results)" if wait else "") + ".</p></div>")
    total = sum(x["n"] for x in t.values())
    trs = "".join(f"<tr><td><span class='gr g{k}'>{k}</span></td><td>{x['n']}</td><td>{x['won']} of {x['n']}</td><td><b>{x['won'] / x['n'] * 100:.0f}%</b></td>"
                  f"<td class='mut'>{x['p'] * 100:.0f}%</td></tr>" for k, x in sorted(t.items()))
    note = ("Judge only when the legs add up: this is " + (f"{total} graded legs, a real test starts at about {MIN_JUDGE}." if total < MIN_JUDGE else f"{total} graded legs.")
            + " The grades hold up if A wins more often than B, and B more than C.")
    return (head + "<table class='pt'><tr><th>Grade</th><th>Legs</th><th>Won</th><th>Hit rate</th><th>Chance given</th></tr>" + trs + "</table>"
            f"<p class='mut'>{escape(note)}" + (f" {wait} more waiting for results." if wait else "") + "</p></div>")

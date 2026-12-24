"""Team names the app cannot match with past results: settle what can be settled by itself, suggest the rest with a best guess."""
import re
from difflib import SequenceMatcher

from scoresense.loader import _clean

FILLER = {"city", "united", "town", "club", "the", "afc", "fc", "sc", "cf", "athletic", "athletico", "sporting", "real", "de", "la", "le", "rovers", "wanderers"}
PLACEHOLDER = re.compile(r"\b(tbd|tbc|to be (decided|confirmed)|winner|loser|runner[- ]?up|group [a-z0-9]+)\b|\bu[- ]?(1[5-9]|2[0-3])\b|\b(ii|iii|reserves?|youth|women|ladies)$", re.I)
GUESS_AT = 0.72      # similarity needed before a best guess is offered
NOT_FIRST = re.compile(r"\b(?:(?P<women>women|ladies|femen\w*|femin\w*|frauen|w$)|(?P<second>ii|reserves?|b$|jong|amateure)|(?P<third>iii)|u ?(?P<under>\d\d))\b")


def is_placeholder(name):
    return bool(PLACEHOLDER.search(name.strip()))


def _core(name):
    return " ".join(t for t in _clean(name).split() if t not in FILLER)


def which_team(name):
    """Which of a club's teams a name means: "" for the first, else women, second, third or an age. "II" counts for Willem II too, which is fine: only a difference matters."""
    m = NOT_FIRST.search(_clean(name))
    return (m.group("under") or m.lastgroup) if m else ""


def known_names(conn):
    """Every team with past matches, home or away (a team that only ever played away still counts)."""
    return sorted({r[0] for r in conn.execute("SELECT home FROM matches UNION SELECT away FROM matches")})


class Index:
    """Known names prepared once, so each unknown name is compared with a handful of look-alikes, never with every team (that froze the phone)."""

    def __init__(self, known):
        self.by_core = {}
        for k in known:
            self.by_core.setdefault(_core(k), []).append(k)
        self.team = {kc: which_team(kc) for kc in self.by_core}
        self.tok = {}
        for kc in self.by_core:
            for t in set(kc.split()):
                self.tok.setdefault(t, set()).add(kc)
                self.tok.setdefault("~" + t[:4], set()).add(kc)       # same first letters: catches Wolves / Wolverhampton, Man / Manchester


def _match(name, idx):
    """(best known name, score, sure). Sure = the names differ only in accents, FC / City / United and the like, and one known team fits."""
    core = _core(name)
    if core and len(idx.by_core.get(core, [])) == 1:
        return idx.by_core[core][0], 1.0, True
    toks = set(core.split())
    near = set()
    for t in toks:
        near |= idx.tok.get(t, set()) | idx.tok.get("~" + t[:4], set())
    mine = which_team(name)
    near = {kc for kc in near if idx.team[kc] == mine}      # Espanyol W is not Espanyol
    if not near:
        return None, 0.0, False
    sub = [k for kc in near for k in idx.by_core[kc] if toks and set(kc.split()) and (toks <= set(kc.split()) or set(kc.split()) <= toks)]
    if len(sub) == 1 and len(core.split()[0]) > 3:
        return sub[0], 0.95, False
    sm = SequenceMatcher(None, "", core)
    best, score = None, 0.0
    for kc in near:
        sm.set_seq1(kc)
        if sm.real_quick_ratio() <= score or sm.quick_ratio() <= score:
            continue
        r = sm.ratio()
        if r > score:
            best, score = kc, r
    return (idx.by_core[best][0], score, False) if best else (None, 0.0, False)


def rename_listed(conn, alias, name, day):
    """A name fix counts for the coming games already listed too. Where the game is there under the right name as well, the second one goes and leaves its price: one real game in the list twice
    could end up on one slip twice."""
    for f in conn.execute("SELECT rowid AS id, date, home, away, odds_h, odds_d, odds_a FROM fixtures WHERE (home=? OR away=?) AND date>=?", (alias, alias, day)).fetchall():
        h, a = (name if t == alias else t for t in (f["home"], f["away"]))
        if not conn.execute("UPDATE OR IGNORE fixtures SET home=?, away=? WHERE rowid=?", (h, a, f["id"])).rowcount:
            conn.execute("DELETE FROM fixtures WHERE rowid=?", (f["id"],))
            conn.execute("UPDATE fixtures SET odds_h=?, odds_d=?, odds_a=? WHERE date=? AND home=? AND away=? AND odds_h IS NULL", (f["odds_h"], f["odds_d"], f["odds_a"], f["date"], h, a))


_CACHE = {}


def review(conn, day):
    """Settle the clear matches (saved as name fixes), and list the rest: with a best guess, or with no history. Repeated taps within a minute reuse the answer."""
    import time
    key = (day, conn.execute("SELECT COUNT(*) FROM fixtures").fetchone()[0], conn.execute("SELECT COUNT(*) FROM aliases").fetchone()[0], conn.execute("SELECT COUNT(*) FROM matches").fetchone()[0])
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < 60:
        return hit[1]
    out = _review(conn, day)
    _CACHE.clear()
    _CACHE[key] = (time.time(), out)
    return out


def _review(conn, day):
    known = known_names(conn)
    ks = set(known)
    idx = Index(known)
    ours = {t: o for t, o in conn.execute("SELECT theirs, ours FROM espn_names") if o in ks}          # the cups' spelling of a club -> its league's: the league's model knows only that one
    have = {r[0] for r in conn.execute("SELECT alias FROM aliases")}
    names = sorted({t for r in conn.execute("SELECT home, away FROM fixtures WHERE date >= ?", (day,)) for t in r if t} - ks - have)
    auto, guesses, nohist, hidden = [], [], [], 0
    for n in names:
        if is_placeholder(n):
            hidden += 1
            continue
        best, score, sure = _match(n, idx)
        best = ours.get(best, best)
        if best and sure:
            conn.execute("INSERT OR IGNORE INTO aliases (alias, canonical) VALUES (?,?)", (n, best))
            rename_listed(conn, n, best, day)
            auto.append((n, best))
        elif best and score >= GUESS_AT:
            guesses.append((n, best))
        else:
            nohist.append(n)
    if auto:
        conn.commit()
    return {"auto": auto, "guesses": guesses, "nohistory": nohist, "hidden": hidden}


# Long club names the score feeds use, whatever an older saved name fix says: these were once settled to spellings no result has
# ("Atletico Madrid", "FC Cologne"), so the clubs' games had no past results behind them and the model skipped them.
FIXED = {"Club Atlético de Madrid": "Ath Madrid", "Atletico Madrid": "Ath Madrid", "Athletic Club": "Ath Bilbao", "FC Bayern München": "Bayern Munich", "Bayern München": "Bayern Munich",
         "1. FC Cologne": "FC Koln", "FC Cologne": "FC Koln", "1. FC Köln": "FC Koln"}
ONCE_A_SEASON = ("E0", "SP1", "D1", "I1")      # leagues whose games come from the season-long list: each pair meets once at each ground


def tidy_fixtures(conn, today):
    """Gives every coming league game its club's usual name, and drops the leftovers: the same game under a second spelling, and the old date of a game that
    has been moved (it is priced on its new date, or already played). Returns (renamed, dropped)."""
    for alias, name in FIXED.items():
        conn.execute("INSERT OR REPLACE INTO aliases (alias, canonical) VALUES (?,?)", (alias, name))
    renamed = dropped = 0
    q = ",".join("?" * len(ONCE_A_SEASON))
    for f in conn.execute(f"SELECT rowid AS id, date, league, home, away, odds_h FROM fixtures WHERE date>=? AND league IN ({q})", (today, *ONCE_A_SEASON)).fetchall():
        h, a = FIXED.get(f["home"], f["home"]), FIXED.get(f["away"], f["away"])
        if (h, a) == (f["home"], f["away"]):
            continue
        if conn.execute("UPDATE OR IGNORE fixtures SET home=?, away=? WHERE rowid=?", (h, a, f["id"])).rowcount:
            renamed += 1
        else:                                       # the right spelling is already listed for that day
            conn.execute("DELETE FROM fixtures WHERE rowid=?", (f["id"],))
            dropped += 1
    season = f"{int(today[:4]) - (today[5:7] < '07')}-07-01"
    dropped += conn.execute(
        f"DELETE FROM fixtures WHERE date>=? AND odds_h IS NULL AND league IN ({q}) AND ("
        "EXISTS (SELECT 1 FROM matches m WHERE m.league=fixtures.league AND m.home=fixtures.home AND m.away=fixtures.away AND m.hg IS NOT NULL AND m.date>=?) OR "
        "EXISTS (SELECT 1 FROM fixtures o WHERE o.league=fixtures.league AND o.home=fixtures.home AND o.away=fixtures.away AND o.date<>fixtures.date AND o.date>=? AND o.odds_h IS NOT NULL))",
        (today, *ONCE_A_SEASON, season, today)).rowcount
    conn.commit()
    return renamed, dropped


def drop_misread(conn, games, today):
    """games: the season lists as just read, names settled. A club plays once a day: a coming game without a price that is on no list, while its league's list gives one of the two clubs another
    game that day, was stored under a wrong name and goes (Espanyol's games stood there as Barcelona's)."""
    listed = {(g["date"], g["home"], g["away"]) for g in games}
    busy = {(g["date"], g["league"], t) for g in games for t in (g["home"], g["away"])}
    wrong = [(f["id"],) for f in conn.execute("SELECT rowid AS id, date, league, home, away FROM fixtures WHERE date>=? AND odds_h IS NULL", (today,))
             if (f["date"], f["home"], f["away"]) not in listed and any((f["date"], f["league"], t) in busy for t in (f["home"], f["away"]))]
    conn.executemany("DELETE FROM fixtures WHERE rowid=?", wrong)


def same_game(h1, a1, h2, a2):
    """Are these two listings the same game under different spellings? Both sides must match: the same name once FC / City / United are dropped,
    or one name's words all inside the other's (Brighton / Brighton Hove Albion). A club's women, youth or second team is never its first team."""
    def side(x, y):
        tx, ty = set(_core(x).split()), set(_core(y).split())
        return bool(tx and ty) and (tx <= ty or ty <= tx) and which_team(x) == which_team(y)
    return side(h1, h2) and side(a1, a2)

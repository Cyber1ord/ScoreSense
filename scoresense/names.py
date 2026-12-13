"""Team names the app cannot match with past results: settle what can be settled by itself, suggest the rest with a best guess."""
import re
from difflib import SequenceMatcher

from scoresense.loader import _clean

FILLER = {"city", "united", "town", "club", "the", "afc", "fc", "sc", "cf", "athletic", "athletico", "sporting", "real", "de", "la", "le", "rovers", "wanderers"}
PLACEHOLDER = re.compile(r"\b(tbd|tbc|to be (decided|confirmed)|winner|loser|runner[- ]?up|group [a-z0-9]+)\b|\bu[- ]?(1[5-9]|2[0-3])\b|\b(ii|iii|reserves?|youth|women|ladies)$", re.I)
GUESS_AT = 0.72      # similarity needed before a best guess is offered


def is_placeholder(name):
    return bool(PLACEHOLDER.search(name.strip()))


def _core(name):
    return " ".join(t for t in _clean(name).split() if t not in FILLER)


def known_names(conn):
    """Every team with past matches, home or away (a team that only ever played away still counts)."""
    return sorted({r[0] for r in conn.execute("SELECT home FROM matches UNION SELECT away FROM matches")})


class Index:
    """Known names prepared once, so each unknown name is compared with a handful of look-alikes, never with every team (that froze the phone)."""

    def __init__(self, known):
        self.by_core = {}
        for k in known:
            self.by_core.setdefault(_core(k), []).append(k)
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
    have = {r[0] for r in conn.execute("SELECT alias FROM aliases")}
    names = sorted({t for r in conn.execute("SELECT home, away FROM fixtures WHERE date >= ?", (day,)) for t in r if t} - ks - have)
    auto, guesses, nohist, hidden = [], [], [], 0
    for n in names:
        if is_placeholder(n):
            hidden += 1
            continue
        best, score, sure = _match(n, idx)
        if best and sure:
            conn.execute("INSERT OR IGNORE INTO aliases (alias, canonical) VALUES (?,?)", (n, best))
            auto.append((n, best))
        elif best and score >= GUESS_AT:
            guesses.append((n, best))
        else:
            nohist.append(n)
    if auto:
        conn.commit()
    return {"auto": auto, "guesses": guesses, "nohistory": nohist, "hidden": hidden}


def same_game(h1, a1, h2, a2):
    """Are these two listings the same game under different spellings? Both sides must match: the same name once FC / City / United are dropped,
    or one name's words all inside the other's (Brighton / Brighton Hove Albion)."""
    def side(x, y):
        cx, cy = _core(x), _core(y)
        if not cx or not cy:
            return False
        tx, ty = set(cx.split()), set(cy.split())
        return cx == cy or tx <= ty or ty <= tx
    return side(h1, h2) and side(a1, a2)

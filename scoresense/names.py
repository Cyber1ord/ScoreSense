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


def _match(name, known):
    """(best known name, score, sure). Sure = the names differ only in accents, FC / City / United and the like, and one known team fits."""
    core = _core(name)
    by_core = {}
    for k in known:
        by_core.setdefault(_core(k), []).append(k)
    if core and len(by_core.get(core, [])) == 1:
        return by_core[core][0], 1.0, True
    cands = [(SequenceMatcher(None, core, kc).ratio(), k) for kc, ks in by_core.items() for k in ks]
    sub = [k for kc, ks in by_core.items() for k in ks if core and kc and (set(core.split()) <= set(kc.split()) or set(kc.split()) <= set(core.split())) and len(set(core.split()) & set(kc.split())) >= 1]
    if len(sub) == 1 and len(core.split()[0]) > 3:
        return sub[0], 0.95, False
    if not cands:
        return None, 0.0, False
    score, best = max(cands)
    return best, score, False


def review(conn, day):
    """Settle the clear matches (saved as name fixes), and list the rest: with a best guess, or with no history."""
    known = known_names(conn)
    ks = set(known)
    have = {r[0] for r in conn.execute("SELECT alias FROM aliases")}
    names = sorted({t for r in conn.execute("SELECT home, away FROM fixtures WHERE date >= ?", (day,)) for t in r if t} - ks - have)
    auto, guesses, nohist, hidden = [], [], [], 0
    for n in names:
        if is_placeholder(n):
            hidden += 1
            continue
        best, score, sure = _match(n, known)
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

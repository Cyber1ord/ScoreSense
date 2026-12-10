"""Turns the text a phone's text reader found in a slip screenshot into the app's one-line-per-pick format. It only trusts a leg when it
sees a market name the app knows, two team names just above it, a pick and a price; anything else is left out for him to type."""
import re

MARKETS = ("Win/Draw/Win", "Win with 1UP", "Win with 2UP", "Double chance", "Double chance 1UP", "Home lead by 1", "Away lead by 1",
           "Team over 0.5", "Team over 1.5", "Over 1.5", "Over 1.5 early goals", "Match over 0.5", "Over 3.5", "Both halves under 1.5",
           "Home win either half", "Away win either half")
_KNOWN = {m.lower(): m for m in MARKETS}
_ODDS = re.compile(r"^\d{1,3}[.,]\d{2}$")
_NOISE = re.compile(r"^(\d{1,2}/\d{1,2}([ /]\d{1,4})?([ ,]+\d{1,2}:\d{2})?|\d{1,2}:\d{2}|open|settled|my bets|pending|won|lost|cash ?out|total odds.*|stake.*|potential.*|ticket.*|booking.*)$", re.I)
_SPLIT = re.compile(r"^(.+?)\s+(?:v|vs|vs\.|-|–)\s+(.+)$", re.I)


def _is_odds(s):
    return bool(_ODDS.match(s))


def _teams(lines, i):
    for j in range(i - 1, max(-1, i - 6), -1):                   # a "Home v Away" line just above
        s = lines[j]
        if lines[j].lower() in _KNOWN or _is_odds(s) or _NOISE.match(s):
            if lines[j].lower() in _KNOWN or _is_odds(s):
                break
            continue
        m = _SPLIT.match(s)
        if m:
            return m.group(1).strip(), m.group(2).strip()
        break
    got = []
    for j in range(i - 1, -1, -1):                                  # otherwise the two lines above
        s = lines[j]
        if s.lower() in _KNOWN or _is_odds(s):
            break
        if _NOISE.match(s):
            continue
        got.append(s)
        if len(got) == 2:
            return got[1], got[0]
    return None


def parse(text):
    """Returns (lines text, notes about legs that could not be read)."""
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    out, bad, used = [], [], set()
    for i, s in enumerate(lines):
        market = _KNOWN.get(s.lower())
        if not market or i in used:
            continue
        teams = _teams(lines, i)
        pick = lines[i + 1] if i + 1 < len(lines) and not _is_odds(lines[i + 1]) else None
        if pick and pick.lower() in _KNOWN:      # a pick that reads like a market name ("Over 1.5" for the market "Over 1.5")
            used.add(i + 1)
        odds = next((l for l in lines[i + 1:i + 4] if _is_odds(l)), None)
        if not (teams and pick and odds):
            bad.append(f"{market}: could not read the teams, pick or price")
            continue
        out.append(f"{teams[0]} v {teams[1]} | {market} | {pick} | {odds.replace(',', '.')}")
    return "\n".join(out), bad

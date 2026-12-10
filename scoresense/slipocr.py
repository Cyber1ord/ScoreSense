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


_GAME = re.compile(r"^game\s*id", re.I)
_VS = re.compile(r"^(.+?)\s+vs?\.?\s+(.+)$", re.I)
_AT = re.compile(r"@\s*(\d{1,3}[.,]\d{1,3})")
_LABELS = {"pick", "market", "outcome"}


def _ticket_market(market, pick, odds_pick):
    """SportyBet's own market name on the ticket page -> (our market name, our pick text), or None."""
    m = re.sub(r"\s+", " ", market).strip()
    low = m.lower().replace(" -", "-").replace("- ", "-")
    if low == "1x2-1up":
        return "Win with 1UP", pick
    if low == "1x2-2up":
        return "Win with 2UP", pick
    if low == "1x2":
        return "Win/Draw/Win", pick
    if low == "double chance-1up":
        return "Double chance 1UP", pick
    if low == "double chance":
        return "Double chance", pick
    if low == "over/under":
        return {"0.5": "Match over 0.5", "1.5": "Over 1.5", "3.5": "Over 3.5"}.get(pick.replace("Over ", "").strip()), pick
    t = re.match(r"^(.+?)\s+over/under$", m, re.I)
    if t:
        line = pick.replace("Over", "").strip()
        if line == "0.5":
            return "Team over 0.5", f"{t.group(1)} O0.5"
        if line == "1.5":
            return "Team over 1.5", f"{t.group(1)} Over 1.5"
    return None


def parse_ticket(text):
    """SportyBet's Ticket Details page: each leg starts at 'Game ID', then 'Home vs Away', then Pick ... @odds, Market ..., Outcome ...
    Works whether the reader gives 'Pick Home @1.03' on one line or the labels and values in separate blocks."""
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    chunks, cur = [], None
    for l in lines:
        if _GAME.match(l):
            cur = []
            chunks.append(cur)
        elif cur is not None:
            cur.append(l)
    out, bad = [], []
    for ch in chunks:
        teams = next((_VS.match(l) for l in ch if _VS.match(l) and not l.lower().startswith(("pick", "market", "outcome", "ft score"))), None)
        at = next((l for l in ch if _AT.search(l)), None)
        if not at:
            bad.append("a game with no readable pick and price")
            continue
        hit = _AT.search(at)
        odds = hit.group(1).replace(",", ".")
        before = at[:hit.start()]                                   # a stray icon in front of the line can be read as "@" or letters
        found = re.search(r"\bpick\b\s*(.*)$", before, re.I)
        pick = (found.group(1) if found else before).strip()
        rest = [l for l in ch[ch.index(at) + 1:] if l.lower() not in _LABELS]
        mline = next((l for l in ch if re.match(r"^\W{0,3}\s*market\b", l, re.I)), None)
        market = re.sub(r"^\W{0,3}\s*market\s*", "", mline, flags=re.I).strip() if mline and mline.lower() != "market" else (rest[0] if rest else "")
        if not teams:
            bad.append(f"{market or 'a game'}: could not read the teams")
            continue
        mapped = _ticket_market(market, pick, pick) if market else None
        if not mapped or not mapped[0]:
            bad.append(f"{teams.group(1).strip()} v {teams.group(2).strip()}: market '{market or '?'}' is one I cannot enter, type it yourself")
            continue
        out.append(f"{teams.group(1).strip()} v {teams.group(2).strip()} | {mapped[0]} | {mapped[1]} | {odds}")
    return "\n".join(out), bad


def parse(text):
    """Returns (lines text, notes about legs that could not be read)."""
    ticket, tbad = parse_ticket(text)
    if ticket or tbad:
        return ticket, tbad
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

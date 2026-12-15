"""Turns the text a phone's text reader found in a slip screenshot into the app's one-line-per-pick format. It only trusts a leg when it
sees a market name the app knows, two team names just above it, a pick and a price; anything else is left out for him to type."""
import re

MARKETS = ("Win/Draw/Win", "Win with 1UP", "Win with 2UP", "Double chance", "Double chance 1UP", "Home lead by 1", "Away lead by 1",
           "Team over 0.5", "Team over 1.5", "Over 1.5", "Over 1.5 early goals", "Match over 0.5", "Over 3.5", "Both halves under 1.5",
           "Home win either half", "Away win either half", "Basketball winner")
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
_AT = re.compile(r"@\s*(\d{1,3}[.,]\d{1,3}|\d{3})")
_LABELS = {"pick", "market", "outcome"}
_KICK = re.compile(r"(\d{1,2}/\d{1,2})\s+(\d{1,2}:\d{2})")


def _ticket_market(market, pick, odds_pick):
    """SportyBet's own market name on the ticket page -> (our market name, our pick text), or None."""
    m = re.sub(r"\s+", " ", market).strip()
    key = re.sub(r"[^a-z0-9/%]+", "", m.lower())          # drop dashes, '=', '~', spaces: readers garble them
    up = "1up" if key.endswith("1up") else "2up" if key.endswith("2up") else ""
    body = key[:-3] if up else key
    if re.fullmatch(r"1[x%*k]2", body):                   # 'x' is often read as % or *
        return {"1up": "Win with 1UP", "2up": "Win with 2UP", "": "Win/Draw/Win"}[up], pick
    if body in ("doublechance", "doublechanc"):
        return ("Double chance 1UP" if up == "1up" else "Double chance"), pick
    yn = re.sub(r"(?i)^(yes|no)\b.*$", lambda m: m.group(1).capitalize(), pick.strip()) if re.match(r"(?i)^(yes|no)\b", pick.strip()) else pick.strip()
    if key.startswith("bothhalvesunder1") and key.endswith("5"):
        return "Both halves under 1.5", yn
    t = re.match(r"^(home|away) team to win either half$", m, re.I)
    if t:
        return f"{t.group(1).capitalize()} win either half", yn
    lead = re.match(r"^(h|a)\w{0,6}team\w{0,4}by1go", key) or re.match(r"^(h|a)\w{0,3}teamto?leadby1goal", key)
    if lead and re.match(r"(?i)^(yes|no)\b", pick.strip()):      # "Home Team to lead by 1 Goal at any time"
        return ("Home lead by 1" if lead.group(1) == "h" else "Away lead by 1"), yn
    if "overtime" in key or key.endswith("inclovertime"):          # basketball: SportyBet counts overtime
        if key.startswith("winner"):
            side = pick.strip().lower()
            return ("Basketball winner", side.capitalize()) if side in ("home", "away") else None
        bo2 = re.match(r"^(over|under)\s*(\d{2,3}(?:\.\d)?)$", pick.strip(), re.I)
        if key.startswith("over/under") and bo2:
            return f"Basketball {bo2.group(1).lower()} {bo2.group(2)}", f"{bo2.group(1).capitalize()} {bo2.group(2)}"
        return None
    if key in ("gg/ng", "ggng", "bothteamstoscore", "btts"):
        return "Both teams to score", yn
    if key in ("drawnobet", "dnb"):
        return "Draw no bet", pick.strip().capitalize()
    half = re.match(r"^(1st|first|2nd|second)\s*half\W*(?:-\s*)?over/under$", m, re.I)
    ou = re.match(r"^(over|under)\s*(\d(?:\.\d)?)$", pick.strip(), re.I)
    if half and ou and ou.group(1).lower() == "over" and ou.group(2) in ("0.5", "1.5", "2.5"):
        return f"{'First' if half.group(1).lower() in ('1st', 'first') else 'Second'} half over {ou.group(2)}", f"Over {ou.group(2)}"
    bc = re.match(r"^(bookings|corners)over/under$", key)
    bo = re.match(r"^(over|under)\s*(\d{1,2}(?:\.\d)?)$", pick.strip(), re.I)
    if bc and bo:                       # cards (bookings) and corners totals: no chance of its own yet, but the leg and its result are kept
        return f"{bc.group(1).capitalize()} {bo.group(1).lower()} {bo.group(2)}", f"{bo.group(1).capitalize()} {bo.group(2)}"
    early = key in ("over/under-earlygoals", "over/underearlygoals", "earlygoals")
    if (key == "over/under" or early) and ou:
        line = ou.group(2)
        if ou.group(1).lower() == "over" and line in ("0.5", "1.5", "2.5", "3.5", "4.5"):
            if early:
                return f"Over {line} early goals", f"Over {line} early goals"
            return {"0.5": "Match over 0.5"}.get(line, f"Over {line}"), f"Over {line}"
        if ou.group(1).lower() == "under" and line in ("1.5", "2.5", "3.5") and not early:
            return f"Under {line}", f"Under {line}"
        return None
    t = re.match(r"^(.+?)\s+over/under$", m, re.I)
    if t:
        line = pick.replace("Over", "").strip()
        if line == "0.5":
            return "Team over 0.5", f"{t.group(1)} O0.5"
        if line == "1.5":
            return "Team over 1.5", f"{t.group(1)} Over 1.5"
    return None


_PRICE = re.compile(r"(?<![\d.,])(\d{1,3}[.,]\d{2})(?![\d])")
_NOT_TEAMS = ("pick", "market", "outcome", "ft score", "game id", "ticket", "total")


_USABLE = re.compile(r"(?i)(home or draw|draw or away|home or away|home|draw|away|yes|no|(?:over|under)\s*\d{1,3}(?:\.\d)?)")


def _clean_pick(t):
    t = re.sub(r"[✓✔✗✘×]+", "", t or "").strip()
    t = re.sub(r"(?i)^(over|under)\s*0?5$", r"\1 0.5", t)
    t = re.sub(r"(?i)^(over|under)\s*15$", r"\1 1.5", t)
    t = re.sub(r"(?i)^(over|under)\s*25$", r"\1 2.5", t)
    t = re.sub(r"(?i)^(over|under)\s*(\d{3})(\d)$", r"\1 \2.\3", t)            # a basketball line that lost its decimal point: 1545 -> 154.5
    return t


def _norm_pick(t):
    return re.sub(r"[^a-z0-9.]+", "", t.lower())


def _infer_market(pick, garbled, ch, near, home, away):
    """(our market, our pick) from what is left of a leg whose Market line could not be read, or None. Careful: only the cases that cannot be mistaken for another market."""
    p = re.sub(r"\s+", " ", pick.strip()).lower()
    g = re.sub(r"[^a-z0-9]+", "", (garbled or "").lower())
    if any(re.search(r"(?i)\b1up\s+achieved", l) for l in ch) and p in ("home", "draw", "away"):
        return "Win with 1UP", pick
    if any(re.search(r"(?i)\b2up\s+achieved", l) for l in ch) and p in ("home", "draw", "away"):
        return "Win with 2UP", pick
    if p in ("home or draw", "draw or away", "home or away"):
        return ("Double chance 1UP" if g.endswith("1up") else "Double chance"), pick
    if p in ("home", "draw", "away") and g.startswith("1") and len(g) <= 8 and "up" not in g:
        return "Win/Draw/Win", pick
    ou = re.match(r"^over (0\.5|1\.5)$", p)
    if ou:                                       # a team's own total: a line elsewhere near the leg names the team ("Liverpool Over/Under")
        for l in near:
            t = re.match(r"^\W{0,3}\s*(?:market\s*)?(.+?)\s+over/under$", l.strip(), re.I)
            if t and max(_sim(t.group(1), home), _sim(t.group(1), away)) >= 0.7:
                return _ticket_market(l.strip().split(None, 1)[1] if re.match(r"(?i)^\W{0,3}\s*market\b", l) else l.strip(), pick, pick)
    return None


_FT = re.compile(r"(?:ft|final)\s*score\D{0,3}(\d{1,3})\s*[:\-]\s*(\d{1,3})", re.I)
_LABEL_LINE = re.compile(r"^\W{0,3}\s*(?:pick|market|outcome|ft score|game id|market tracker)\b", re.I)


def _settle(market, pick, home, away, hg, ag):
    """'Won' or 'Lost' for a full-time market from the final score, or '' when the market cannot be settled from the score alone."""
    total, p = hg + ag, re.sub(r"\s+", " ", pick.strip()).lower()
    if market == "Win/Draw/Win":
        ok = {"home": hg > ag, "draw": hg == ag, "away": hg < ag}.get(p)
    elif market == "Double chance":
        ok = {"home or draw": hg >= ag, "draw or away": hg <= ag, "home or away": hg != ag}.get(p)
    elif market == "Match over 0.5":
        ok = total > 0
    elif market in ("Over 1.5", "Over 2.5", "Over 3.5", "Over 4.5"):
        ok = total > float(market.split()[1])
    elif market in ("Under 1.5", "Under 2.5", "Under 3.5"):
        ok = total < float(market.split()[1])
    elif market == "Both teams to score":
        ok = {"yes": hg > 0 and ag > 0, "no": hg == 0 or ag == 0}.get(p)
    elif market == "Basketball winner":
        ok = {"home": hg > ag, "away": hg < ag}.get(p)
    elif market.startswith("Basketball over ") or market.startswith("Basketball under "):
        line = float(market.split()[-1])
        ok = (hg + ag > line) if market.startswith("Basketball over") else (hg + ag < line)
    elif market in ("Home lead by 1", "Away lead by 1"):
        ok = True if p == "yes" and (hg - ag if market.startswith("Home") else ag - hg) >= 1 else None   # a lead at any time cannot be ruled out from the final score
    elif market in ("Team over 0.5", "Team over 1.5"):
        t = re.match(r"^(.+?)\s+(?:O0\.5|Over 1\.5)$", pick.strip())
        if not t:
            return ""
        goals = hg if _sim(t.group(1), home) >= _sim(t.group(1), away) else ag
        ok = goals > (0 if market.endswith("0.5") else 1)
    else:
        return ""
    return "" if ok is None else "Won" if ok else "Lost"


def _join_vs(lines):
    """A long fixture ("Alianza Lima vs Universitario de Deportes") is often read as two or three lines: 'A vs' / 'B', 'A' / 'vs B' or 'A' / 'vs' / 'B'. Put it back on one line."""
    skip = re.compile(r"^\W{0,3}\s*(?:pick|market|outcome|ft score|game id|ticket|total|market tracker)\b", re.I)
    ok = lambda l: not skip.match(l) and not _PRICE.search(l) and not _AT.search(l)
    out, i = [], 0
    while i < len(lines):
        l = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if re.fullmatch(r"(?i)vs?\.?", l) and out and ok(out[-1]) and nxt and ok(nxt):
            out[-1] = f"{out[-1]} vs {nxt}"; i += 2; continue
        if re.match(r"(?i)^vs?\.?\s+\S", l) and out and ok(out[-1]) and not _VS.match(out[-1]) and ok(l):
            rest = re.sub(r"(?i)^vs?\.?\s+", "", l)
            out[-1] = f"{out[-1]} vs {rest}"; i += 1; continue
        if re.search(r"(?i)\S\s+vs?\.?$", l) and nxt and ok(nxt) and ok(l):
            head = re.sub(r"(?i)\s+vs?\.?$", "", l)
            out.append(f"{head} vs {nxt}"); i += 2; continue
        out.append(l); i += 1
    return out


def parse_ticket(text):
    """SportyBet's Ticket Details page: each leg is 'Home vs Away', then Pick ... @odds, Market ..., Outcome ...
    Works whether the reader gives 'Pick Home @1.03' on one line or the labels and values in separate blocks, and when it garbles the @ sign."""
    lines = _join_vs([l.strip() for l in (text or "").splitlines() if l.strip()])
    starts = [i for i, l in enumerate(lines) if _VS.match(l) and not l.lower().lstrip("©®@ ").startswith(_NOT_TEAMS)]
    out, bad = [], []
    for n, i in enumerate(starts):
        ch = lines[i + 1:(starts[n + 1] if n + 1 < len(starts) else len(lines))]
        teams = _VS.match(lines[i])
        at = (next((l for l in ch if _AT.search(l)), None)
              or next((l for l in ch if re.search(r"\bpick\b", l, re.I) and _PRICE.search(l)), None)
              or next((l for l in ch if _PRICE.search(l) and not re.match(r"^\W{0,3}\s*(?:market|outcome|ft score)", l, re.I)), None))
        if not at:
            continue            # not a leg (a heading, or text the reader invented)
        hit = _AT.search(at) or list(_PRICE.finditer(at))[-1]
        odds = (hit.group(1)).replace(",", ".")
        if re.fullmatch(r"\d{3}", odds):            # a reader that lost the decimal point: 137 -> 1.37
            odds = f"{odds[0]}.{odds[1:]}"
        before = at[:hit.start()]
        found = re.search(r"\bpick\b\s*(.*)$", before, re.I)
        pick = _clean_pick(re.sub(r"[@©®\s]+$", "", (found.group(1) if found else before)).strip())
        oline = next((l for l in ch if re.match(r"^\W{0,3}\s*outcome\b", l, re.I)), None)
        outcome = _clean_pick(re.sub(r"^\W{0,3}\s*outcome\s*", "", oline, flags=re.I).strip()) if oline else ""
        achieved = any(re.search(r"(?i)\b(1up|2up|earlygoals|early goals)\s+achieved", l) for l in ch)   # paid out early: a win whatever the final score
        use_outcome = False
        if not _USABLE.fullmatch(pick) and _USABLE.fullmatch(outcome):   # the Pick line was garbled: the Outcome line is the next best text
            pick, use_outcome = outcome, True
        known = re.search(r"(?i)\b(home or draw|draw or away|home or away|home|draw|away)\b\s*$", pick)
        if known and re.match(r"^\W*\w{0,4}\W*\w{0,5}\s+(home|draw|away)", pick, re.I):
            pick = known.group(0).strip() if known.group(0).lower() in ("home", "draw", "away") else pick[known.start():]
        result = ""
        if achieved:
            result = "Won"
        elif outcome and not use_outcome and _USABLE.fullmatch(outcome) and _USABLE.fullmatch(pick):
            result = "Won" if _norm_pick(outcome) == _norm_pick(pick) else "Lost"
        if not result and not use_outcome and not outcome and _USABLE.fullmatch(pick):       # labels and values came in separate blocks: the last plain value is the Outcome
            plain = [_clean_pick(l) for l in ch if l is not at and not _LABEL_LINE.match(l) and _USABLE.fullmatch(_clean_pick(l)) and l.lower() not in _LABELS]
            if plain:
                result = "Won" if _norm_pick(plain[-1]) == _norm_pick(pick) else "Lost"
        rest = [l for l in ch[ch.index(at) + 1:] if l.lower() not in _LABELS]
        mline = next((l for l in ch if re.match(r"^\W{0,3}\s*market\b", l, re.I)), None)
        market = re.sub(r"^\W{0,3}\s*market\s*", "", mline, flags=re.I).strip() if mline and mline.lower() != "market" else ""
        home, away = teams.group(1).strip(), teams.group(2).strip()
        candidates = ([market] if market else []) + [l for l in ch if l is not at and not re.match(r"^\W{0,3}\s*(?:pick|outcome|ft score|game id|market tracker)", l, re.I)
                                                      and not re.search(r"(?i)achieved|enjoy", l)] + ([rest[0]] if rest else [])
        mapped, market_used = None, market
        for cand in candidates:                       # the phone reader sometimes drops the Market line or moves its value: try every other line
            cand = re.sub(r"^\W{0,3}\s*market\s*", "", cand, flags=re.I).strip()
            got = _ticket_market(cand, pick, pick) if cand else None
            if got and got[0]:
                mapped, market_used = got, cand
                break
        if mapped and mapped[0] in ("Team over 0.5", "Team over 1.5"):   # snap a garbled team name ("Elche CEF") to the real one
            name = re.sub(r"\s+(O0\.5|Over 1\.5)$", "", mapped[1])
            snapped = _fix_team(name, home) if _sim(name, home) >= _sim(name, away) else _fix_team(name, away)
            mapped = (mapped[0], mapped[1].replace(name, snapped, 1))
        if not mapped or not mapped[0]:           # the Market line was lost or garbled: work it out from the pick and the rest of the leg
            end = starts[n + 1] if n + 1 < len(starts) else len(lines)
            mapped = _infer_market(pick, market_used, ch, lines[max(0, i - 2):end + 6], home, away)
        if not mapped or not mapped[0]:
            bad.append(f"{home} v {away}: market '{market_used or '?'}' is one I cannot enter, type it yourself")
            continue
        ft = next((_FT.search(l) for l in [lines[i - 1]] + ch if _FT.search(l)), None)
        if not result and ft:                          # no Outcome line (or not readable): settle from the final score where the market allows
            result = _settle(mapped[0], mapped[1], home, away, int(ft.group(1)), int(ft.group(2)))
        kk = _KICK.search(lines[i - 1]) if i > 0 and _GAME.match(lines[i - 1].lstrip("©®@ ")) else None      # the "Game ID: 123 | 12/12 20:45" line just above the teams
        out.append(f"{home} v {away} | {mapped[0]} | {mapped[1]} | {odds}" + (f" | {result}" if result else "") + (f" | kick {kk.group(1)} {kk.group(2)}" if kk else ""))
    # a "Market ..." line whose teams the reader garbled: say so instead of silently dropping the leg
    seen = sum(1 for l in lines if re.match(r"^\W{0,3}\s*market\b", l, re.I))
    if seen > len(out) + len(bad):
        used = " ".join(out + bad)
        left = [l for l in lines if _AT.search(l) and re.search(r"\bpick\b", l, re.I)]
        left = [re.sub(r"(?i)^\W{0,3}\s*pick\s*", "", l) for l in left]
        left = [l for l in left if l.split("@")[0].strip().lower() not in used.lower()] or left
        bad.append(f"{seen - len(out) - len(bad)} leg(s): could not read the teams" + (f" (its pick line: {left[0]})" if left else ""))
    return "\n".join(out), bad


_OPEN = re.compile(r"^\W{0,4}\s*(?:\W{0,3}\s*)?(?P<pick>[^@]+?)\s*@\s*(?P<odds>\d{1,3}[.,]\d{2})\s+(?P<market>\S.*)$")


def _fix_team(name, wanted):
    """A reader sometimes drops letters from a team name ('M hur FC'); the market line spells it out, so snap to it when it is clearly the same."""
    from difflib import SequenceMatcher
    return wanted if name != wanted and SequenceMatcher(None, name.lower(), wanted.lower()).ratio() >= 0.55 else name


def _sim(a, b):
    from difflib import SequenceMatcher
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def parse_openbets(text):
    """SportyBet's Open Bets / Bet History card. A leg is 'Pick @odds Market' plus a 'Home vs Away' line, but a phone reader gives the lines in any
    order (teams before or after the pick line, other text between), so the pick lines and the team lines are collected apart and then paired:
    a team market ('Macarthur FC Over/Under') goes to the game that has that team, the rest go in the order they appear."""
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    picks, games = [], []
    for i, l in enumerate(lines):
        m = _OPEN.match(l)
        if m and not re.search(r"(?i)cash ?out|pot\. ?win|stake", l):
            picks.append((i, m))
            continue
        v = _VS.match(l)
        if v and not l.lower().lstrip("©®@ ").startswith(_NOT_TEAMS) and not _NOISE.match(l) and "@" not in l:
            games.append((i, v.group(1).strip(), v.group(2).strip()))
    taken, pair = set(), {}
    for n, (i, m) in enumerate(picks):                       # team markets first: the market names one of the two teams
        t = re.match(r"^(.+?)\s+over/under$", m.group("market").strip(), re.I)
        if not t:
            continue
        best = max(((max(_sim(h, t.group(1)), _sim(a, t.group(1))), -abs(g - i), g) for g, h, a in games if g not in taken), default=None)
        if best and best[0] >= 0.55:
            pair[n] = best[2]
            taken.add(best[2])
    rest = [g for g, _, _ in games if g not in taken]
    for n, (i, m) in enumerate(picks):                       # then nearest free game, earliest pick first
        if n in pair or not rest:
            continue
        g = min(rest, key=lambda g: abs(g - i))
        pair[n] = g
        rest.remove(g)
    by = {g: (h, a) for g, h, a in games}
    out, bad = [], []
    for n, (i, m) in enumerate(picks):
        if n not in pair:
            continue
        home, away = by[pair[n]]
        pick, market = re.sub(r"^[^\w]+", "", m.group("pick")).strip(), m.group("market").strip()
        pick = re.sub(r"(?i)^(over|under)\s*0?5$", r"\1 0.5", pick)
        t = re.match(r"^(.+?)\s+over/under$", market, re.I)
        if t:                                                  # a reader may drop letters of a team name; the market line spells it out
            name = t.group(1).strip()
            if _sim(home, name) >= _sim(away, name):
                home = _fix_team(home, name)
            else:
                away = _fix_team(away, name)
        mapped = _ticket_market(market, pick, pick)
        if not mapped or not mapped[0]:
            bad.append(f"{home} v {away}: market '{market}' is one I cannot enter, type it yourself")
            continue
        out.append(f"{home} v {away} | {mapped[0]} | {mapped[1]} | {m.group('odds').replace(',', '.')}")
    return "\n".join(out), bad


def parse(text):
    """Returns (lines text, notes about legs that could not be read)."""
    ob, obad = parse_openbets(text)
    if ob:
        return ob, obad
    ticket, tbad = parse_ticket(text)
    if ticket:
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
    return "\n".join(out), (bad if out or not tbad else tbad)

_TID = re.compile(r"(?i)\b(?:ticket|bet|booking)\s*(?:id|no\.?|number|code)\b\s*[:#.]?\s*([A-Za-z0-9]{5,20})\b")
_PLACED = re.compile(r"(?i)\b(?:placed|bet\s*time|date)\b\D{0,12}(\d{1,2})[/.-](\d{1,2})\b")


def ticket_id(text):
    """The ticket number printed on a slip picture, or '' when the text has none."""
    for m in _TID.finditer(text or ""):
        v = m.group(1)
        if any(ch.isdigit() for ch in v):
            return v.upper()
    return ""


def placed_date(text):
    """The day the ticket was placed as dd/mm, or ''."""
    m = _PLACED.search(text or "")
    if not m:
        return ""
    d, mo = int(m.group(1)), int(m.group(2))
    return f"{d:02d}/{mo:02d}" if 1 <= d <= 31 and 1 <= mo <= 12 else ""

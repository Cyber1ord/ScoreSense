"""The Simulator page: pick two teams, see 10,000 matches with My model's numbers, and watch one of them in 3D. The files of the 3D match are in scoresense/sim/ and come from the app itself."""
import difflib
import json
import pkgutil
from datetime import date
from html import escape
from urllib.parse import urlencode

from scoresense import lock, names, shipped, simulator, version
from scoresense.fixtures import ask_row
from scoresense.loader import LEAGUE_NAMES, _clean
from scoresense.outlook import half_share

KIND = {"js": "text/javascript; charset=utf-8", "css": "text/css; charset=utf-8", "webp": "image/webp", "png": "image/png", "bin": "application/octet-stream"}
FILES = ("page.js", "page.css", "three.min.js", "players.js", "motion.js", "stadium.js", "match.js", "view.js", "players.bin", "body.webp", "nor.webp", "heads.webp", "part.png", "grass.webp", "tuft.png", "crowd.webp")
STAMP = version.VERSION + "." + version.build_number()
NAMES = {"goals": "Goals", "shots": "Shots", "on": "On target", "corners": "Corners", "yellow": "Yellow cards", "red": "Red cards", "offsides": "Offsides", "fouls": "Fouls", "ball": "Ball share"}


def asset(name):
    """(content type, bytes, how long the phone may keep it) of one file of the 3D match, or None."""
    try:
        data = pkgutil.get_data("scoresense", "sim/" + name) if name in FILES else None
    except OSError:
        data = None
    return (KIND[name.rsplit(".", 1)[1]], data, "private, max-age=2592000" if version.build_number() else "no-store") if data else None


def _json(name, value):
    return f"<script type='application/json' id='{name}'>{json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('<', chr(92) + 'u003c')}</script>"


# what people type, where it looks nothing like the club's name here or more like another club's
NICK = {"psg": "Paris SG", "spurs": "Tottenham", "juve": "Juventus", "inter milan": "Inter", "man u": "Man United", "man utd": "Man United", "barca": "Barcelona", "atletico": "Ath Madrid", "atleti": "Ath Madrid",
        "real": "Real Madrid", "bvb": "Dortmund", "super eagles": "Nigeria"}


def _find(typed, clubs, other):
    """(the club as the app names it, None), or (None, the nearest name there is). Capitals, accents and FC do not matter."""
    if typed in clubs or typed in other:
        return other.get(typed, typed), None
    said, plain = _clean(typed), {_clean(n): n for n in (*other, *clubs)}
    if NICK.get(said) in clubs or said in plain:
        club = NICK[said] if NICK.get(said) in clubs else plain[said]
        return other.get(club, club), None
    best, score, _ = names._match(typed, names.Index(clubs))
    if best and score >= 0.6:
        return None, best
    near = difflib.get_close_matches(said, list(plain), 1, 0.75)
    return None, other.get(plain[near[0]], plain[near[0]]) if near else None


def _picker(rows, home, away, clubs, other, league_name):
    """The form: a listed game in one tap, or any two teams, with names offered while he types."""
    order, groups = {k: i for i, k in enumerate(LEAGUE_NAMES)}, {}
    days = sorted({r["date"] for r in rows})[:3]
    for r in sorted((r for r in rows if r["date"] in days and lock.result_of(r["breakdown"])), key=lambda r: (r["date"], order.get(r["league"], 999), league_name(r["league"]), r["time"] or "", r["home"])):
        groups.setdefault((r["date"], r["league"]), []).append(r)
    listed = "".join(f"<optgroup label=\"{date.fromisoformat(d):%a %d %b} · {escape(league_name(lg))}\">" + "".join(
        f"<option value='{escape(urlencode({'home': r['home'], 'away': r['away']}))}'{' selected' if (r['home'], r['away']) == (home, away) else ''}>{escape(r['home'])} v {escape(r['away'])}</option>" for r in g) + "</optgroup>"
        for (d, lg), g in groups.items())
    leagues, also = sorted({lg for _, lg in clubs}), {}
    for theirs, ours in other.items():
        also.setdefault(ours, []).append(theirs)
    for nick, club in NICK.items():
        also.setdefault(club, []).append(nick)
    at = {lg: i for i, lg in enumerate(leagues)}
    team = lambda k, title, v: (f"<div class='ms-in'><label class='f' for='ms-{k}'>{title}</label><input id='ms-{k}' name='{k}' value=\"{escape(v)}\" required autocomplete='off' autocapitalize='words' spellcheck='false' "
                                f"placeholder='Type a team'><div class='ms-sug' hidden></div></div>")
    return ("<form id='ms-form' class='card' method='get' action='/sim' autocomplete='off'>"
            + (f"<label class='f' for='ms-list' style='margin-top:0'>A game on your list</label><select id='ms-list' style='width:100%'><option value=''>Choose a game</option>{listed}</select>" if listed else "")
            + f"<div class='ms-pair'>{team('home', 'Home team', home)}<button type='button' id='ms-swap' aria-label='Swap the two teams'>⇅</button>{team('away', 'Away team', away)}</div>"
            "<button class='go' id='ms-play'>Play 10,000 matches</button></form>"
            + _json("ms-clubs", {"l": [league_name(lg) for lg in leagues], "c": [[n, at[lg], *also.get(n, [])] for n, lg in sorted(clubs, key=lambda x: (order.get(x[1], 999), x[0]))]}))      # the big leagues are offered first


def _count(k, v):
    return f"{v:.0f}%" if k == "ball" else f"{v:.2f}" if k == "red" else f"{v:.1f}"


def _results(s, h, a, kits):
    """The 10,000 matches in numbers."""
    top, pct = max(range(3), key=lambda i: s["p"][i]), lambda x: f"{x * 100:.0f}%"
    dot = lambda i: f"<i class='ms-dot' style='background:{kits[i]['kit']['shirt']}'></i>"
    head = (f"<div class='ms-teams'><span>{dot(0)}{escape(h)}</span><span>{escape(a)}{dot(1)}</span></div><div class='hdarow ms-hda'>"
            + "".join(f"<div class='hda{' top' if i == top else ''}'><span>{n}</span><b>{pct(s['p'][i])}</b></div>" for i, n in enumerate(("Home win", "Draw", "Away win"))) + "</div>")
    most = s["scores"][0][1]
    scores = "".join(f"<tr><td>{x.replace('-', ' – ')}</td><td><div class='ms-bar'><i style='width:{100 * p / most:.0f}%'></i></div></td><td>{p * 100:.1f}%</td></tr>" for x, p in s["scores"])
    table = "".join(f"<tr><td>{_count(k, s['avg'][k][0])}</td><td>{NAMES[k]}</td><td>{_count(k, s['avg'][k][1])}</td></tr>" for k in simulator.COUNTS)
    lo, hi = s["span"]["corners"]
    return head, ("<div class='card ms-num'><h3>The 10,000 matches in numbers</h3><div class='k'>Scores that came up most</div>"
                  f"<table class='ms-sc'>{scores}</table>"
                  f"<div class='pgrid'><div class='po'><span>Over 2.5 goals</span><b>{pct(s['over25'])}</b></div><div class='po'><span>Both teams score</span><b>{pct(s['both'])}</b></div></div>"
                  f"<div class='k' style='margin-top:16px'>A usual match</div><table class='ms-tb'><tr><th>{escape(h)}</th><th></th><th>{escape(a)}</th></tr>{table}</table>"
                  f"<p class='mut'>Corners swing a lot: 8 matches in 10 had {lo} to {hi} in all.</p></div>")


def body(c, rows, day, q, league_name):
    one = lambda k: (q.get(k) or [""])[0].strip()[:80]
    clubs, other = simulator.known(c)
    have = {n for n, _ in clubs} | {other.get(t, t) for r in rows for t in (r["home"], r["away"])}          # a listed newcomer without past games can still play
    typed = [one("home"), one("away")]
    found = [_find(t, have, other) if t else (None, None) for t in typed]
    h, a = (f[0] or t for f, t in zip(found, typed))
    top = ("<h1>Match <i>simulator</i></h1><p class='sub'>Pair any two teams. They play 10,000 matches with My model's numbers, and you can watch one of them in 3D.</p>"
           f"<link rel='stylesheet' href='/sim3d/page.css?v={STAMP}'>" + _picker(rows, h, a, clubs, other, league_name))
    end = f"<script src='/sim3d/page.js?v={STAMP}'></script>"
    say = lambda t: f"<div class='msg'>{t}</div>"
    if not all(typed):
        return top + (say("Pick both teams.") if any(typed) else "") + end
    for i, (club, near) in enumerate(found):
        if not club:
            pair = {"home": h, "away": a, ("home", "away")[i]: near}
            top += say(f"There are no past games of {escape(typed[i])} here." + (f" Did you mean <a href='/sim?{escape(urlencode(pair))}'>{escape(near)}</a>?" if near else ""))
    if not all(f[0] for f in found):
        return top + end
    if h == a:
        return top + say("Pick two different teams.") + end
    same = lambda t, club: other.get(t, t) == club
    row = next((r for r in rows if same(r["home"], h) and same(r["away"], a) and lock.result_of(r["breakdown"])), None)
    listed = row is not None
    row = row or ask_row(c, h, a, day)
    s = simulator.simulate(c, h, a, row["date"], row)
    if not s:
        return top + say("There is nothing to go on for this pair: no past games of both, and no bookmaker price.") + end
    dress = simulator.kits(h, a, shipped.read(simulator.SIDES).get("clubs", {}), other)
    head, numbers = _results(s, h, a, dress)
    where = (f"On your list for {date.fromisoformat(row['date']):%a %d %b}. These are My model's own chances for the game." if listed else
             "Not on your list, so no bookmaker price is in it: this is the app's model alone, which is weaker than a game with a price.")
    notes = "".join(f" {escape(n)}" for n in row.get("notes") or [])
    if s["few"]:
        notes += f" No shots or corners on record for {escape(' and '.join(s['few']))}, so usual numbers stand in."
    send = {"h": h, "a": a, "x": list(simulator.codes(h, a)), "k": dress, "keys": list(simulator.COUNTS), "g": s["games"], "seen": s["seen"], "n": simulator.N, "share": round(half_share(c), 3), "v": STAMP}
    return (top + f"<div class='card ms-top'>{head}<p class='mut'>{where}{notes}</p><button class='go' id='ms-go'>▶ Watch one match in 3D</button><div id='ms'></div></div>{numbers}"
            "<p class='mut'>One match is one roll of the dice, so it will often go against the chances above. Nothing here changes a pick or a record.</p>"
            + ABOUT + _json("ms-data", send) + end)


ABOUT = """<details class='ms-about'><summary>Where the numbers and the players come from</summary>
<p>Win, draw, loss, goals, corners and cards are My model's. Shots and fouls come from each club's last 30 games and the expected goals. Offsides and ball share come from ESPN's game pages. No free source counts throw-ins, so they are left out.</p>
<p>In the 3D match nobody follows a script: the 22 players look for space, mark, press, pass and shoot on their own. A director behind the scenes only makes sure that the goals and cards are those of the match in numbers. Shots, corners and offsides come up by themselves and never more often than in the table.</p>
<p>The players are stock figures from a free library, not real footballers. The best-known clubs wear their usual colours and patterns, all others a plain kit in the club's colours. No badges and no sponsors. Player models and some movements: Microsoft Rocketbox avatar library, Copyright (c) 2020 Microsoft, MIT licence. Other movements: Carnegie Mellon University motion capture database, mocap.cs.cmu.edu, created with funding from NSF EIA-0196217. 3D engine: three.js, Copyright 2010-2021 three.js authors, MIT licence.</p>
<p>MIT licence: Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.</p></details>"""

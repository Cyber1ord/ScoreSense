"""The match simulator: two teams play 10,000 matches with the numbers My model gives them, and any of those matches can be watched in 3D.
Results, goals, corners and cards are My model's own. Shots, fouls, offsides and the share of the ball come from the clubs' past games. Nothing here is saved and no pick reads it."""
import colorsys
import re
import unicodedata
import zlib

import numpy as np

from scoresense import lock, mymodel, shipped, signals, strips
from scoresense.context import spellings
from scoresense.fixtures import _team_league

SIDES = "sides.json.gz"        # {"home", "away": offsides a game, "clubs": {name: [games, caught offside, caught others, share of the ball, shirt, second shirt, offsides a side in its league]}}
N, SHOWN, SIZE = 10_000, 60, 12                                               # matches played, how many of them the page gets, and 0 to 11 goals a side
COUNTS = ("goals", "shots", "on", "corners", "yellow", "red", "offsides", "fouls", "ball")
TYPICAL = 2.7                                                                 # goals in a game when nothing says how many

_I, _J = np.indices((SIZE, SIZE))
_FACT = np.cumprod(np.r_[1.0, np.arange(1.0, SIZE)])
MARKS = {**{f"Over {k}.5 goals": _I + _J > k for k in range(5)}, "Both teams to score: Yes": (_I > 0) & (_J > 0), "Home team to score": _I > 0, "Away team to score": _J > 0,
         "Home team over 1.5": _I > 1, "Away team over 1.5": _J > 1, "Home team over 2.5": _I > 2, "Away team over 2.5": _J > 2}


def score_table(goals, result, said=None):
    """How often each score comes up: chance goals around the expected ones, bent until the table agrees with My model's goal chances (said) and, exactly, with its result."""
    t = np.outer(*(np.exp(-m) * m ** np.arange(SIZE) / _FACT for m in goals))
    bend = [(MARKS[k], float(p)) for k, p in (said or {}).items() if k in MARKS and 0.001 < p < 0.999]
    for _ in range(60 if bend else 1):
        for yes, p in bend:
            have = t[yes].sum() / t.sum()
            t = np.where(yes, t * (p / have), t * ((1 - p) / (1 - have)))
        for side, p in zip((_I > _J, _I == _J, _I < _J), result):
            t[side] *= max(p, 1e-6) / t[side].sum()
    return t / t.sum()


# A count is the usual one for that side of the pitch in the clubs' leagues, moved by how far the side should be ahead beyond the usual home edge, by the club's own last 30 games and by what its opponent
# lets others do.
# name: (column, goals when the clubs have no past figures, goals beside their past figures, own figures, the opponent's, the usual home and away number).
# Learned on games before August 2025; on the 27,540 team games after it every one of these beat the league average, the goals alone and the past figures alone.
WEIGHT = {"shots": ("shots", 0.222, 0.136, 0.71, 0.76, 14.1, 11.5), "on": ("sot", 0.261, 0.183, 0.65, 0.43, 4.8, 3.9), "corners": ("c", 0.226, 0.171, 0.46, 0.49, 5.4, 4.4),
          "yellow": ("yc", -0.085, -0.050, 0.73, 0.73, 2.0, 2.25), "fouls": ("f", -0.028, -0.010, 1.24, 1.15, 12.0, 12.3)}
LAST, FEW = 30, 5                                                             # games of a club that count, and how few of them are too few
RED = 0.0462                                                                  # red cards for each card point, where a yellow is one point and a red two


def _other(conn):
    return dict(conn.execute("SELECT theirs, ours FROM espn_names WHERE theirs <> ours AND EXISTS (SELECT 1 FROM matches WHERE home = ours OR away = ours)").fetchall())


def known(conn):
    """([(club, the league it plays most in)], {another spelling of a club: that name}): the clubs to pick from, each once. ESPN's cups spell "Man City" as "Manchester City"."""
    league = {}
    for club, lg, n in conn.execute("SELECT t, league, COUNT(*) FROM (SELECT home AS t, league FROM matches UNION ALL SELECT away, league FROM matches) GROUP BY t, league"):
        if n > league.get(club, ("", 0))[1]:
            league[club] = (lg, n)
    other = _other(conn)
    return sorted((c, lg) for c, (lg, _) in league.items() if c not in other), other


def _usual(conn, league, day):
    """{count: (home side's, away side's)} average of a league, or of all leagues when it has too few figures. Some sources write nought twice when they have no number."""
    part = ", ".join(f"AVG(CASE WHEN {c}_h + {c}_a > 0 THEN {c}_h END), AVG(CASE WHEN {c}_h + {c}_a > 0 THEN {c}_a END), COALESCE(SUM({c}_h + {c}_a > 0), 0)" for c, *_ in WEIGHT.values())
    ask = lambda extra, *args: conn.execute(f"SELECT {part} FROM matches WHERE date < ?{extra}", (day, *args)).fetchone()
    tries = [ask(" AND league = ?", league)]
    if min(tries[0][2::3]) < 60:
        tries.append(ask(""))
    out = {}
    for i, (k, w) in enumerate(WEIGHT.items()):
        r = next((x for x in tries if x[3 * i + 2] >= 60), None)
        out[k] = (r[3 * i], r[3 * i + 1]) if r else w[5:]
    return out


def _past(conn, names, day):
    """{count: (games, the club's average, its opponents' average)} of the club's last games before the day. names: every way it is spelled here."""
    cols, q = [w[0] for w in WEIGHT.values()], ",".join("?" * len(names))
    rows = conn.execute(f"SELECT home IN ({q}), {', '.join(f'{c}_h, {c}_a' for c in cols)} FROM matches WHERE (home IN ({q}) OR away IN ({q})) AND date < ? ORDER BY date DESC LIMIT 120", (*names * 3, day)).fetchall()
    out = {}
    for i, k in enumerate(WEIGHT):
        got = [(r[1 + 2 * i], r[2 + 2 * i]) if r[0] else (r[2 + 2 * i], r[1 + 2 * i]) for r in rows if (r[1 + 2 * i] or 0) + (r[2 + 2 * i] or 0) > 0 and None not in (r[1 + 2 * i], r[2 + 2 * i])][:LAST]
        out[k] = (len(got), *(sum(x) / len(got) for x in zip(*got))) if got else (0, 0.0, 0.0)
    return out


def averages(conn, home, away, day, goals, means=None):
    """The number of shots, corners, cards and so on to expect of each side: {count: (home, away)}, and "few": the clubs that had no figures of their own.
    means: corners and cards as My model has them, where a red card counts double."""
    ours = _other(conn)
    main, same = [ours.get(t, t) for t in (home, away)], spellings(conn)
    usual = [_usual(conn, _team_league(conn, t), day) for t in main]
    past = [_past(conn, same.get(t, (t,)), day) for t in main]
    ahead = max(-2.5, min(2.5, goals[0] - goals[1])) - signals.HOME_EDGE
    out = {"few": [t for t, p in zip((home, away), past) if p["shots"][0] < FEW]}
    for k, (_, alone, beside, own, other, *_) in WEIGHT.items():
        base = [(usual[0][k][s] + usual[1][k][s]) / 2 for s in (0, 1)]
        mid, two = sum(base) / 2, []
        for s in (0, 1):
            (n, mine, _), (m, _, lets) = past[s][k], past[1 - s][k]
            v = base[s] * (1 + (ahead if s == 0 else -ahead) * (alone + (beside - alone) * min(n, m) / LAST))
            v += own * (mine - mid) * n / (n + 20) + other * (lets - mid) * m / (m + 20)
            two.append(min(max(v, 0.2 * base[s]), 3 * base[s]))
        out[k] = tuple(two)
    means = means or {}
    if means.get("corners"):
        out["corners"] = tuple(means["corners"])
    points = means.get("cards") or [y / (1 - 2 * RED) for y in out["yellow"]]
    out["yellow"], out["red"] = tuple(p * (1 - 2 * RED) for p in points), tuple(p * RED for p in points)
    out["on"] = tuple(max(v, g + 0.5) for v, g in zip(out["on"], goals))
    out["shots"] = tuple(max(v, o + 1.5) for v, o in zip(out["shots"], out["on"]))
    out["offsides"], out["ball"] = _offsides_and_ball(*main, goals)
    return out


def _offsides_and_ball(home, away, goals):
    """What ESPN's game pages say of both clubs (6,880 games of 2026). Offsides hang mostly on the other side's line, three times as much as on the attackers' own habit."""
    d = shipped.read(SIDES)
    flat = (d.get("home", 1.8), d.get("away", 1.7))
    none = [0, 0, 0, 0, "", "", sum(flat) / 2]
    club = [d.get("clubs", {}).get(t, none) for t in (home, away)]
    usual, off = (club[0][6] + club[1][6]) / 2, []
    for s in (0, 1):
        me, him = club[s], club[1 - s]
        own, line = ((x[i] / x[0] - x[6]) * x[0] / (x[0] + 5) if x[0] else 0.0 for x, i in ((me, 1), (him, 2)))
        off.append(max(0.3, usual * flat[s] * 2 / sum(flat) + 0.33 * own + 0.94 * line))
    if club[0][0] and club[1][0]:
        a, b = ((x[3] - 50) * x[0] / (x[0] + 2) for x in club)
        ball = 50 + 1.73 + 0.863 * (a - b)
    else:
        ball = 50 + 4.65 * (goals[0] - goals[1])
    ball = min(max(ball, 25.0), 75.0)
    return tuple(off), (ball, 100 - ball)


def play(table, av, n=N, seed=None):
    """n matches: {count: whole numbers, one row a match, home and away}. Every score comes up as often as the table says, to the match. One hidden pressure for each side, the two pulling
    against each other, moves its saves, its shots off target and its corners together: that gives the swings and the links measured on 13,763 real games."""
    rng = np.random.default_rng(seed)
    line = np.lexsort(((_I + _J).ravel(), np.sign(_J - _I).ravel()))           # home wins, draws, away wins, each from few goals to many: every share is then right to one match
    at = line[np.searchsorted(np.cumsum(table.ravel()[line]), (np.arange(n) + rng.random()) / n).clip(max=SIZE * SIZE - 1)]
    rng.shuffle(at)
    goals = np.stack([at // SIZE, at % SIZE], 1)
    z = rng.standard_normal((n, 2))
    z[:, 1] = -0.5 * z[:, 0] + np.sqrt(0.75) * z[:, 1]
    push, mean = np.exp(0.3 * z - 0.045), {k: np.array(v, dtype=float) for k, v in av.items() if k != "few"}
    scored = np.array([(table.sum(1 - s) * np.arange(SIZE)).sum() for s in (0, 1)])
    on = goals + rng.poisson(np.maximum(mean["on"] - scored, 0.3) * push)
    yellow, red = rng.poisson(mean["yellow"], (n, 2)), rng.poisson(mean["red"], (n, 2)).clip(max=2)
    ball = np.rint(mean["ball"][0] + 8 * (0.6 * (z[:, 0] - z[:, 1]) / np.sqrt(3) + 0.8 * rng.standard_normal(n))).clip(20, 80).astype(int)
    return {"goals": goals, "shots": on + rng.poisson((mean["shots"] - mean["on"]) * push), "on": on, "corners": rng.poisson(mean["corners"] * push), "yellow": yellow, "red": red,
            "offsides": rng.poisson(mean["offsides"] * rng.gamma(7.7, 1 / 7.7, (n, 2))), "fouls": np.maximum(rng.poisson(mean["fouls"], (n, 2)), yellow + red), "ball": np.stack([ball, 100 - ball], 1)}


def simulate(conn, home, away, day, row, seed=None):
    """Everything the page shows of 10,000 matches, or None when there is nothing to go on. row: the listed game's own, or fixtures.ask_row's."""
    result = lock.result_of(row["breakdown"])
    if not result:
        return None
    means = row.get("means") or {}
    goals = means.get("goals") or mymodel.split_by_price(TYPICAL, result)
    table = score_table(goals, result, {r["label"]: r["p"] for g in row["breakdown"] for r in g["rows"]})
    av = averages(conn, home, away, day, goals, means)
    g = play(table, av, seed=seed)
    (h, a), both = g["goals"].T, {k: v.sum(1) for k, v in g.items() if k != "ball"}
    score, times = np.unique(h * SIZE + a, return_counts=True)
    seen = {f"{s // SIZE}-{s % SIZE}": int(t) for s, t in sorted(zip(score.tolist(), times.tolist()), key=lambda x: -x[1])}
    return {"p": [float((h > a).mean()), float((h == a).mean()), float((h < a).mean())], "scores": [(s, t / len(h)) for s, t in list(seen.items())[:5]], "seen": seen,
            "over25": float((h + a > 2).mean()), "both": float(((h > 0) & (a > 0)).mean()), "avg": {k: tuple(float(x) for x in v.mean(0)) for k, v in g.items()},
            "span": {k: tuple(int(x) for x in np.percentile(v, (10, 90))) for k, v in both.items()}, "few": av["few"],
            "games": np.stack([g[k][:SHOWN] for k in COUNTS], 1).reshape(SHOWN, -1).tolist()}


_NOT_A_NAME = {"1", "fc", "afc", "cf", "sc", "ac", "fk", "sk", "nk", "cd", "ud", "sd", "ca", "if", "bk", "sv", "tsv", "vfb", "vfl", "the", "de", "and"}


def codes(home, away):
    """Three letters for each on the score line: ARS, QPR, MUN and MCI."""
    def words(name):
        plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
        every = re.findall(r"[A-Za-z0-9]+", plain) or [name.strip()[:3] or "?"]
        return [w for w in every if w.lower() not in _NOT_A_NAME] or every

    def short(w):
        return (w[0][:3] if len(w) == 1 else w[0][0] + w[1][:2] if len(w) == 2 else "".join(x[0] for x in w[:3])).upper()
    h, a = words(home), words(away)
    two = short(h), short(a)
    if two[0] == two[1]:
        two = h[-1][:3].upper(), a[-1][:3].upper()
    return two if two[0] != two[1] else ("HOM", "AWA")


APART = 200                                                                   # two shirts closer than this look alike from the stand (two reds: 30 to 110, white and sky blue: 225)
PLAIN = ("#f1f1f1", "#1b2236", "#f0c832", "#3c8fd6", "#c8202c")
GLOVES = ("#2f9e57", "#e2812a", "#e8c62e", "#8a4fd0", "#9aa3ad", "#d84f9a", "#17b3ad", "#b6e02c")
OTHERS = (("#c8202c", "#f1f1f1"), ("#1b4fb0", "#f1f1f1"), ("#f1f1f1", "#1b2236"), ("#0f7a4d", "#f1f1f1"), ("#f0c832", "#1b2236"), ("#1b2236", "#9fd0f0"), ("#e0702a", "#1b2236"), ("#6cb3e6", "#f1f1f1"),
          ("#7a1f3d", "#9fd0f0"), ("#5a2d91", "#f1f1f1"))                     # for clubs whose colours are not known


def far(a, b):
    """How different two colours look (0 to about 765)."""
    (r, g, b1), (s, h, b2) = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    m = (r + s) / 2
    return ((2 + m / 256) * (r - s) ** 2 + 4 * (g - h) ** 2 + (2 + (255 - m) / 256) * (b1 - b2) ** 2) ** 0.5


def alike(a, b):
    """Could these two shirts be mistaken for each other from the stand? Claret and red could, though they are far apart in numbers; green and blue could not."""
    (h, s, _), (i, t, _) = (colorsys.rgb_to_hsv(*(int(c[n:n + 2], 16) / 255 for n in (1, 3, 5))) for c in (a, b))
    light = [0.3 * int(c[1:3], 16) + 0.59 * int(c[3:5], 16) + 0.11 * int(c[5:7], 16) for c in (a, b)]
    turn = min(abs(h - i), 1 - abs(h - i)) * 360                              # how far apart on the colour circle
    if min(s, t) > 0.45 and turn > 60:
        return far(a, b) <= 150
    return far(a, b) <= APART or (min(s, t) > 0.45 and turn < 30 and abs(light[0] - light[1]) < 90)


def _clash(one, two):
    """The main colours are alike, or one shirt has no colour that the other does not have too. Milan and Inter share the black, but red and blue tell them apart."""
    return alike(one[0], two[0]) or any(all(any(alike(x, y) for y in b) for x in a) for a, b in ((one, two), (two, one)))


def _colours(name, clubs):
    two = [f"#{c}" for c in clubs.get(name, [""] * 6)[4:6] if len(c) == 6]
    return two if two else list(OTHERS[zlib.crc32(name.encode()) % len(OTHERS)])


def _read(on):
    """White or near black, whichever can be read on this colour."""
    return max(("#ffffff", "#12161c"), key=lambda c: far(c, on))


def _strip(shirt, second, name):
    """A plain kit in two colours. The pattern woven into the cloth depends on the name, so a club always looks the same."""
    weave = zlib.crc32(name.encode()) % 8
    return {"shirt": shirt, "sleeve": shirt, "shorts": second, "socks": shirt, "trim": second, "look": None, "second": None, "weave": weave if weave < 6 else None}


def _home(name, clubs):
    """What this club wears at home: the real colours for the best-known clubs (strips.py), the two colours of the shipped file for all others."""
    if name in strips.HOME:
        return {"weave": _strip("", "", name)["weave"], **strips.HOME[name]}
    own = _colours(name, clubs)
    return _strip(own[0], next((c for c in own if far(c, own[0]) > 120), _read(own[0])), name)


def _seen(kit):
    """The colours of a shirt that count from the stand."""
    return [kit["shirt"], kit["second"]] if kit["look"] in ("stripes", "rings", "halves", "checks") else [kit["shirt"]]


def kits(home, away, clubs, other=None):
    """What both sides and their keepers wear: the clubs' colours, no badges. The away side changes when its shirt could be mistaken for the home side's.
    clubs: the shipped file's; other: known()'s other spellings."""
    names = [(other or {}).get(t, t) for t in (home, away)]
    mine, theirs = (_home(n, clubs) for n in names)
    if _clash(_seen(mine), _seen(theirs)):
        shirt = next(c for c in (*_colours(names[1], clubs), *PLAIN) if not any(alike(c, x) for x in _seen(mine)))
        theirs = {**_strip(shirt, _read(shirt), names[1]), "shorts": shirt}                     # a change kit: one colour from top to bottom
    shirts = [mine["shirt"], theirs["shirt"]]
    gloves = sorted(GLOVES, key=lambda c: -min(far(c, x) for x in shirts))[:2]                  # the keepers get the two colours that stand out most
    out = []
    for i, kit in enumerate((mine, theirs)):
        shirt = kit["shirt"]
        ink = kit["trim"] if far(kit["trim"], shirt) > 300 else _read(shirt)
        beside = next((c for c in (kit["second"], kit["sleeve"], kit["trim"], kit["shorts"]) if c and far(c, shirt) > 120), _read(shirt))
        low = next((c for c in (ink, shirt) if far(c, kit["shorts"]) > 250), _read(kit["shorts"]))             # the small number on the shorts
        out.append({"kit": {**kit, "ink": ink, "low": low, "edge": _read(ink) if kit["look"] else None},      # letters on a pattern get an edge
                    "keeper": {**_strip(gloves[i], "#1c1c1c", names[i] + " keeper"), "ink": _read(gloves[i]), "low": "#ffffff", "edge": None, "glove": ("#f4f4f4", "#d7ff3e")[i]},
                    "crowd": [shirt, beside, shirt], "c": next(c for c in (shirt, beside, "#9aa3ad") if far(c, "#080e0c") > 90)})
    return out

"""Builds the history that ships inside the app. Run it before a release:  python3 tools/ship_history.py CACHE_FOLDER [basketball | football | sides]
  scoresense/bbseed.json.gz  this season's college and NBA games with the line they closed at, and how strong each team was at the end of last season
  scoresense/fbseed.json.gz  football: the last twelve months of the leagues and cups that football-data has no prices for, with the last price before kick-off
  scoresense/sides.json.gz   football: how often each club is caught offside, how often it catches others, its share of the ball and its shirt colours (for the match simulator)
ESPN gives a finished game's closing price only on the game's own page, so there is one request a game; the cache folder keeps what was read before."""
import gzip
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas as pd  # noqa: E402

from scoresense import bball, bbline, bloader, divisions, espnleagues, loader, shipped, smallleagues  # noqa: E402

HERE = Path(__file__).resolve().parent.parent / "scoresense"
SAME = {"E0": "eng.1", "E1": "eng.2", "E2": "eng.3", "E3": "eng.4", "EC": "eng.5", "SC0": "sco.1", "SC1": "sco.2", "D1": "ger.1", "D2": "ger.2", "I1": "ita.1", "I2": "ita.2", "SP1": "esp.1",
        "SP2": "esp.2", "F1": "fra.1", "F2": "fra.2", "N1": "ned.1", "B1": "bel.1", "P1": "por.1", "T1": "tur.1", "G1": "gre.1"}      # football-data's league -> ESPN's
# Clubs of the five leagues ESPN has no games for, checked by eye. Names that differ only by FC and the like need no entry.
BY_HAND = {"CFR Cluj-Napoca": "CFR Cluj", "Csíkszereda": "Csikszereda M. Ciuc", "Drogheda United": "Drogheda", "Jagiellonia Bialystok": "Jagiellonia", "KuPS Kuopio": "KuPS", "Lausanne Sports": "Lausanne",
           "Legia Warsaw": "Legia", "MKS Korona Kielce": "Korona Kielce", "Otelul Galati": "Otelul", "Petrolul Ploiesti": "Petrolul", "Raków Czestochowa": "Rakow", "Universitatea Cluj": "U. Cluj",
           "Universitatea Craiova": "Univ. Craiova", "Wisla Krakow": "Wisla", "Zaglebie Lubin": "Zaglebie"}


def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={**bloader.UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=30) as f:
                b = f.read()
                return json.loads(gzip.decompress(b) if f.headers.get("Content-Encoding") == "gzip" else b)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


def cached(folder, name, ids, read, pool):
    """{id: read(id)}, asking only for what the cache folder does not have."""
    path = Path(folder) / (name + ".json")
    have = json.loads(path.read_text()) if path.exists() else {}
    todo = [i for i in ids if i not in have]
    for n, (i, v) in enumerate(zip(todo, pool.map(read, todo)), 1):
        have[i] = v
        if n % 500 == 0:
            print(f"  {name}: {n} of {len(todo)}", flush=True)
            path.write_text(json.dumps(have))
    path.write_text(json.dumps(have))
    return have


def basket(folder, fam, year, today, pool):
    """Every finished game of a season: date, home, away, points, neutral court, line, total, winner prices."""
    path, more, first, last = bloader.DAILY[fam]
    d, end = date(year, *first), min(date(year + 1, *last), today - timedelta(days=1))
    days = [d + timedelta(days=i) for i in range((end - d).days + 1)]
    games = {}
    for data in pool.map(lambda x: get(f"{bloader.ESPN}/{path}/scoreboard?dates={x:%Y%m%d}{more}&limit=400"), days):
        for e, k in bloader.real_games(data):
            row = bloader.parse_scoreboard({"events": [e]}, fam)
            if row:
                games[e["id"]] = dict(row[0], neutral=int(bool(k.get("neutralSite"))))

    def line(i):
        p = next((x for x in (get(f"{bloader.ESPN}/{path}/summary?event={i}").get("pickcenter") or []) if x.get("spread") is not None), None) or {}
        return [p.get("spread"), p.get("overUnder")] + [bbline._dec((p.get(s + "TeamOdds") or {}).get("moneyLine")) for s in ("home", "away")]
    lines = cached(folder, f"{fam}-{year}", list(games), line, pool)
    out = pd.DataFrame([dict(g, spread=lines[i][0], total=lines[i][1], odds_h=lines[i][2], odds_a=lines[i][3]) for i, g in games.items()])
    out["date"] = pd.to_datetime(out["date"])
    for c in ("spread", "total", "odds_h", "odds_a"):
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return bball.add_rest(out.drop_duplicates(["date", "home", "away"]))


def text(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=bloader.UA), timeout=30) as f:
        return f.read().decode("utf-8", "replace")


def spellings(today, pool):
    """{ESPN's name of a club: football-data's}, learned from the games both list: the same day, the same score. Never from the look of a name."""
    year = today.year if today.month >= 8 else today.year - 1
    months = [f"{year - 1}{m:02d}" for m in range(8, 13)] + [f"{year}{m:02d}" for m in range(1, 13)] + [f"{year + 1}{m:02d}" for m in range(1, 7)]
    jobs = [(s, m) for s in SAME.values() for m in months if m <= f"{today:%Y%m}"]
    theirs = {}
    for (s, _), d in zip(jobs, pool.map(lambda j: get(f"{espnleagues.ESPN}/{j[0]}/scoreboard?dates={j[1]}&limit=400"), jobs)):
        theirs.setdefault(s, []).extend(espnleagues.parse_events(d.get("events", []), "x")[0])
    out = dict(BY_HAND)
    for code, slug in SAME.items():
        ours = [r for y in (year - 1, year) for r in loader.parse_results_csv(text(loader.RESULTS_URL.format(season=f"{y % 100:02d}{(y + 1) % 100:02d}", league=code)), code, "")]
        found = smallleagues.pair([(r["date"], r["home"], r["away"], r["hg"], r["ag"]) for r in ours], theirs.get(slug, []))
        left = {x for r in ours for x in (r["home"], r["away"])} - set(found.values())
        if left:
            print(f"  {code}: no ESPN name found for {sorted(left)}")
        out.update(found)
    return out


def football(folder, today):
    """Whole leagues, and of the cups the games with a price. Only the price from before kick-off counts: ESPN also shows other firms' prices from during a game, which know the score."""
    first, played = today - timedelta(days=360), {}
    slugs = [s for s in espnleagues.LEAGUES if s not in smallleagues.FILES.values()]
    months = sorted({f"{first + timedelta(days=i):%Y%m}" for i in range(361)})
    minute = lambda e: int(datetime.fromisoformat(e["date"].replace("Z", "+00:00")).timestamp() // 60)
    with ThreadPoolExecutor(5) as pool:
        jobs = [(s, m) for s in slugs for m in months]
        for (slug, _), data in zip(jobs, pool.map(lambda j: get(f"{espnleagues.ESPN}/{j[0]}/scoreboard?dates={j[1]}&limit=400"), jobs)):
            for e in data.get("events", []):
                done, _ = espnleagues.parse_events([e], espnleagues.PREFIX + slug)
                if done and first <= date.fromisoformat(done[0]["date"]) < today:
                    played[e["id"]] = (slug, minute(e), done[0]["season"], done[0])

        def price(i):
            for p in get(f"{espnleagues.ESPN}/{played[i][0]}/summary?event={i}").get("pickcenter") or []:
                if (p.get("provider") or {}).get("name") == "DraftKings":
                    o = [espnleagues.dec(((((p.get("moneyline") or {}).get(k) or {}).get("close")) or {}).get("odds")) for k in ("home", "draw", "away")]
                    return [round(x, 3) for x in o] if all(o) and 1 < sum(1 / x for x in o) < 1.3 else None
            return None
        prices = cached(folder, "football", list(played), price, pool)
        names = spellings(today, pool)
    out = {}
    for i, (slug, when, season, g) in sorted(played.items(), key=lambda x: (x[1][1], x[0])):
        if prices[i] or not divisions.is_cup("EX:" + slug):
            x = out.setdefault(slug, {"clubs": [], "games": []})
            for club in (g["home"], g["away"]):
                if club not in x["clubs"]:
                    x["clubs"].append(club)
            x["games"].append([when, season, x["clubs"].index(g["home"]), x["clubs"].index(g["away"]), g["hg"], g["ag"], *(prices[i] or [None] * 3)])
    n = [r for x in out.values() for r in x["games"]]
    print(f"football: {len(n)} games in {len(out)} leagues and cups, {sum(r[6] is not None for r in n)} with a price; {len(names)} club names", flush=True)
    save(shipped.FOOTBALL, {"leagues": out, "names": names})


def sides(folder, today):
    """Offsides and share of the ball stand only on a game's own page: this season's league games, and at least the last six months of leagues that run through the year."""
    first, played, shirt = min(today - timedelta(days=183), date(today.year - (today.month < 8), 8, 1)), {}, {}
    slugs = sorted(set(SAME.values()) | {s for s in espnleagues.LEAGUES if not divisions.is_cup("EX:" + s)})
    months = sorted({f"{first + timedelta(days=i):%Y%m}" for i in range((today - first).days + 1)})
    with ThreadPoolExecutor(5) as pool:
        jobs, unknown = [(s, m) for s in slugs for m in months], set()

        def month(j):
            try:
                return get(f"{espnleagues.ESPN}/{j[0]}/scoreboard?dates={j[1]}&limit=400")
            except urllib.error.HTTPError as e:
                if e.code != 400:                                              # 400: ESPN has no league of that name
                    raise
                unknown.add(j[0])
                return {}
        for (slug, _), data in zip(jobs, pool.map(month, jobs)):
            for e in data.get("events", []):
                done, _ = espnleagues.parse_events([e], espnleagues.PREFIX + slug)
                if done and first <= date.fromisoformat(done[0]["date"]) < today:
                    played[e["id"]] = (slug, done[0]["home"], done[0]["away"])
                    for t in e["competitions"][0]["competitors"]:
                        two = [t["team"].get(k) or "" for k in ("color", "alternateColor")]
                        if len(two[0]) == 6:
                            shirt[done[0][t["homeAway"]]] = [x.lower() for x in two]
        print(f"sides: {len(played)} games in {len(slugs)} leagues, colours of {len(shirt)} clubs; ESPN does not know {sorted(unknown)}", flush=True)

        def read(i):
            v = {}
            for t in (get(f"{espnleagues.ESPN}/{played[i][0]}/summary?event={i}").get("boxscore") or {}).get("teams") or []:
                x = {s["name"]: s.get("displayValue") for s in t.get("statistics") or []}
                try:
                    v[t["homeAway"]] = [int(x["offsides"]), float(x["possessionPct"])]
                except (KeyError, TypeError, ValueError):
                    return None
            return [*v["home"], *v["away"]] if len(v) == 2 and v["home"][1] + v["away"][1] > 90 else None
        got = cached(folder, "sides", list(played), read, pool)
        names = spellings(today, pool)
    clubs, total, leagues, where = {names.get(k, k): [0, 0, 0, 0.0] for k in shirt}, [0, 0, 0], {}, {}
    for i, (slug, home, away) in played.items():
        where[names.get(home, home)] = where[names.get(away, away)] = slug
        if not got.get(i):
            continue
        oh, ph, oa, pa = got[i]
        total = [total[0] + 1, total[1] + oh, total[2] + oa]
        leagues[slug] = [x + y for x, y in zip(leagues.get(slug, [0, 0]), (2, oh + oa))]
        for club, mine, theirs, ball in ((home, oh, oa, ph), (away, oa, oh, pa)):
            c = clubs.get(names.get(club, club), [0, 0, 0, 0.0])
            clubs[names.get(club, club)] = [c[0] + 1, c[1] + mine, c[2] + theirs, c[3] + ball]
    shirt, usual = {names.get(k, k): v for k, v in shirt.items()}, (total[1] + total[2]) / total[0] / 2
    league = lambda k: (lambda x: round((x[1] + 30 * usual) / (x[0] + 30), 2))(leagues.get(where.get(k), [0, 0]))      # offsides differ from 0.9 to 2.2 a side between leagues
    out = {"home": round(total[1] / total[0], 3), "away": round(total[2] / total[0], 3), "games": total[0], "until": (today - timedelta(days=1)).isoformat(),
           "clubs": {k: [v[0], v[1], v[2], round(v[3] / v[0], 1) if v[0] else 0, *shirt.get(k, ["", ""]), league(k)] for k, v in sorted(clubs.items())}}
    print(f"sides: {total[0]} games with numbers, {len(out['clubs'])} clubs, offsides {out['home']} home and {out['away']} away", flush=True)
    save("sides.json.gz", out)


def save(name, content):
    data = gzip.compress(json.dumps(content, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0)
    (HERE / name).write_bytes(data)
    print(f"{name}: {len(data) / 1000:.0f} KB")


def basketball(folder, today):
    year = bbline.season(today.isoformat())
    out = {"games": [], "start": {}}
    with ThreadPoolExecutor(5) as pool:
        for fam in bbline.FAMILIES:
            last = basket(folder, fam, year - 1, today, pool)
            end = bbline.LineModel(fam).fit(last, last["date"].max() + pd.Timedelta(days=1), half=bbline.END_HALF).ending()
            out["start"][fam] = {"season": year - 1, "m": {t: round(v, 2) for t, v in end["m"].items()}, "t": {t: round(v, 2) for t, v in end["t"].items()},
                                 **{k: round(end[k], 2) for k in ("edge", "base", "low")}}
            now = basket(folder, fam, year, today, pool)
            clean = lambda v: None if pd.isna(v) else round(float(v), 3)
            out["games"] += [[fam, str(r.date.date()), r.home, r.away, int(r.hp), int(r.ap), int(r.neutral), clean(r.spread), clean(r.total), clean(r.odds_h), clean(r.odds_a)] for r in now.itertuples()]
            print(f"{fam}: {len(last)} games last season, {len(now)} this season, {int(now['spread'].notna().sum())} with a line", flush=True)
    save(shipped.BASKETBALL, out)


if __name__ == "__main__":
    for part in (basketball, football, sides):
        if len(sys.argv) < 3 or sys.argv[2] == part.__name__:
            part(sys.argv[1], date.today())

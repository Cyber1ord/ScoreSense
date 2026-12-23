"""Builds the history that ships inside the app (scoresense/bbseed.json.gz): this season's college and NBA games with the line they closed at, and how strong each team was at the
end of last season. Run it before a release:  python3 tools/ship_history.py CACHE_FOLDER
ESPN gives a finished game's closing line only on the game's own page, so there is one request a game; the cache folder keeps what was read before."""
import gzip
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pandas as pd  # noqa: E402

from scoresense import bball, bbline, bloader  # noqa: E402

HERE = Path(__file__).resolve().parent.parent / "scoresense"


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


def main(folder, today=None):
    today = today or date.today()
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
    data = gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0)
    (HERE / bbline.FILE).write_bytes(data)
    print(f"{bbline.FILE}: {len(data) / 1000:.0f} KB")


if __name__ == "__main__":
    main(sys.argv[1])

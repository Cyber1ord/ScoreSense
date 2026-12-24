"""History that travels inside the app: loaded once, never over what the phone saved itself."""
import gzip
import json
import time
from datetime import datetime, timezone

import pytest

from scoresense import bbline, divisions, shipped
from scoresense.db import connect, init_schema

minute = lambda text: int(datetime.fromisoformat(text).replace(tzinfo=timezone.utc).timestamp() // 60)
FOOT = {"leagues": {"ned.2": {"clubs": ["Roda JC", "Jong PSV", "FC Dordrecht"], "games": [
    [minute("2026-02-06T19:00"), 2025, 0, 1, 2, 1, 1.9, 3.5, 3.8], [minute("2026-08-14T18:00"), 2026, 1, 2, 0, 0, 2.1, 3.4, 3.2], [minute("2026-08-21T18:00"), 2026, 2, 0, 1, 3, None, None, None]]}}}
BALL = {"games": [["NBA", "2026-12-01", "A", "B", 100, 90, 0, -4.5, 220.5, 1.5, 2.6], ["NBA", "2026-12-02", "C", "D", 1, 2, 0, None, None, None, None]], "start": {}}


@pytest.fixture
def conn(tmp_path, monkeypatch):
    c = connect(str(tmp_path / "t.db"))
    init_schema(c)                                                       # the tests start without any shipped history
    files = {shipped.FOOTBALL: FOOT, shipped.BASKETBALL: BALL}
    monkeypatch.setattr(shipped, "raw", lambda name: gzip.compress(json.dumps(files[name]).encode(), mtime=0))
    return c


def games(c):
    return [tuple(r) for r in c.execute("SELECT date, league, season, home, away, hg, ag, odds_h, odds_src FROM matches ORDER BY date")]


def test_results_and_prices_are_added_once(conn):
    assert shipped.load(conn) == 5 and shipped.load(conn) == 0
    assert games(conn) == [("2026-02-06", "EX:ned.2", "2025", "Roda JC", "Jong PSV", 2, 1, 1.9, "saved:espn"), ("2026-08-14", "EX:ned.2", "2026", "Jong PSV", "FC Dordrecht", 0, 0, 2.1, "saved:espn"),
                           ("2026-08-21", "EX:ned.2", "2026", "FC Dordrecht", "Roda JC", 1, 3, None, None)]
    conn.execute("DELETE FROM matches"); conn.commit()
    init_schema(conn)
    assert games(conn) == []                                             # once per file, not at every start


def test_what_the_phone_saved_stays_and_only_its_gaps_are_filled(conn):
    ins = "INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,?)"
    conn.execute(ins, ("2026-02-07", "EX:ned.2", "", "Roda JC", "Jong PSV", 2, 1, None, None, None, None))             # the same late game, dated a day later by a phone on another clock
    conn.execute(ins, ("2026-08-14", "EX:ned.2", None, "Jong PSV", "FC Dordrecht", 0, 0, 2.5, 3.3, 2.7, "saved:sofascore"))
    conn.execute("INSERT INTO bb_close (date, league, home, away, neutral, spread) VALUES ('2026-12-01','NBA','A','B',0,-9.0)"); conn.commit()
    shipped.load(conn)
    assert games(conn)[:2] == [("2026-02-07", "EX:ned.2", "2025", "Roda JC", "Jong PSV", 2, 1, 1.9, "saved:espn"), ("2026-08-14", "EX:ned.2", "2026", "Jong PSV", "FC Dordrecht", 0, 0, 2.5, "saved:sofascore")]
    assert len(games(conn)) == 3
    assert [r[0] for r in conn.execute("SELECT spread FROM bb_close ORDER BY date")] == [-9.0, None] and conn.execute("SELECT COUNT(*) FROM bb_games").fetchone()[0] == 2


def test_dates_are_on_the_phones_own_clock(conn, monkeypatch):
    late = {"leagues": {"arg.2": {"clubs": ["A", "B"], "games": [[minute("2026-05-02T23:30"), 2026, 0, 1, 1, 0, 2.0, 3.0, 4.0]]}}}
    monkeypatch.setattr(shipped, "raw", lambda name: gzip.compress(json.dumps(late if name == shipped.FOOTBALL else BALL).encode(), mtime=0))
    monkeypatch.setenv("TZ", "Africa/Lagos"); time.tzset()
    try:
        shipped.load(conn)
        assert games(conn)[0][0] == "2026-05-03"                         # 00:30 in Lagos
    finally:
        monkeypatch.setenv("TZ", "UTC"); time.tzset()


# ---- the real files
@pytest.fixture(scope="module")
def real(tmp_path_factory):
    c = connect(str(tmp_path_factory.mktemp("s") / "real.db"))
    init_schema(c)
    return c


@pytest.mark.shipped
def test_the_basketball_file(real):
    n = dict(real.execute("SELECT league, COUNT(*) FROM bb_close WHERE spread IS NOT NULL GROUP BY league").fetchall())
    assert n["NCAA"] > 2000 and n["NBA"] > 400 and real.execute("SELECT COUNT(*) FROM bb_games WHERE league='NCAA'").fetchone()[0] > 2500
    assert real.execute("SELECT COUNT(*) FROM bb_close b LEFT JOIN bb_games g USING (date, home, away) WHERE g.hp IS NULL").fetchone()[0] == 0
    p = shipped.read(shipped.BASKETBALL)["start"]
    assert len(p["NCAA"]["m"]) > 340 and len(p["NBA"]["m"]) == 30 and 2 < p["NCAA"]["edge"] < 4 and p["NBA"]["season"] == 2025
    assert bbline.build(real, "NCAA", "2026-12-24") is not None


@pytest.mark.shipped
def test_the_football_file(real):
    from scoresense import espnleagues, smallleagues
    n = {r[0]: r[1:] for r in real.execute("SELECT league, COUNT(*), SUM(odds_h IS NOT NULL), COUNT(DISTINCT season) FROM matches GROUP BY league").fetchall()}
    assert len(n) > 40 and sum(x[1] for x in n.values()) > 9000 and not {"EX:" + s for s in smallleagues.FILES.values()} & set(n)      # those get their prices from football-data
    assert all(k[3:] in espnleagues.LEAGUES for k in n) and all(x[0] == x[1] for k, x in n.items() if divisions.is_cup(k))              # cup games travel only for their price
    o = real.execute("SELECT MIN(1/odds_h+1/odds_d+1/odds_a), MAX(1/odds_h+1/odds_d+1/odds_a) FROM matches WHERE odds_h IS NOT NULL").fetchone()
    assert 1.0 < o[0] and o[1] < 1.3
    assert real.execute("SELECT COUNT(*) FROM matches WHERE COALESCE(season,'')=''").fetchone()[0] == 0
    names = dict(tuple(r) for r in real.execute("SELECT theirs, ours FROM espn_names"))
    assert len(names) > 400 and names["Brighton & Hove Albion"] == "Brighton" and names["Red Star FC 93"] == "Red Star" and names["Rangers"] == "Rangers"
    assert not {"Berwick Rangers", "Red Star Belgrade", "Lincoln Red Imps", "Oxford City", "England"} & set(names)                       # each of these was once read as somebody else

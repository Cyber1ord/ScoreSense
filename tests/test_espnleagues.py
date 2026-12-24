import json

from scoresense import espnleagues as el
from scoresense.db import connect, init_schema


def ev(day, home, away, hs=None, as_=None, done=False, odds=None, eid="1"):
    comp = {"competitors": [{"homeAway": "home", "team": {"displayName": home}, "score": str(hs) if hs is not None else "0"},
                            {"homeAway": "away", "team": {"displayName": away}, "score": str(as_) if as_ is not None else "0"}]}
    if odds is not None:
        comp["odds"] = odds
    return {"id": eid, "date": day, "status": {"type": {"completed": done}}, "competitions": [comp]}


def line(h, d, a, ou_line="o2.5", over="-110", under="-110"):
    return [{"moneyline": {"home": {"close": {"odds": h}}, "away": {"close": {"odds": a}}, "draw": {"close": {"odds": d}}},
             "total": {"over": {"close": {"line": ou_line, "odds": over}}, "under": {"close": {"line": ou_line.replace("o", "u"), "odds": under}}}}]


def test_american_to_decimal():
    assert abs(el.dec("+140") - 2.4) < 1e-9
    assert abs(el.dec("-170") - (1 + 100 / 170)) < 1e-9
    assert el.dec("EVEN") == 2.0
    assert el.dec(None) is None and el.dec("") is None and el.dec("abc") is None


def test_parse_splits_played_games_from_fixtures_and_reads_odds():
    events = [ev("2026-12-05T08:00Z", "Adelaide", "Perth", 2, 1, done=True),
              ev("2026-12-20T08:00Z", "Sydney", "Melbourne", odds=line("+140", "+280", "+165"), eid="2"),
              ev("2026-12-21T08:00Z", "Brisbane", "Wellington", odds=[None], eid="3")]
    played, fixtures = el.parse_events(events, "EX:aus.1")
    assert [(p["home"], p["away"], p["hg"], p["ag"]) for p in played] == [("Adelaide", "Perth", 2, 1)]
    f = {x["home"]: x for x in fixtures}
    assert f["Sydney"]["odds_h"] == 2.4 and abs(f["Sydney"]["odds_d"] - 3.8) < 1e-9 and abs(f["Sydney"]["odds_a"] - 2.65) < 1e-9
    assert f["Brisbane"]["odds_h"] is None          # no price posted yet: still a fixture
    assert f["Sydney"]["league"] == "EX:aus.1"


def test_total_line_other_than_2_5_is_turned_into_an_over_2_5_price():
    events = [ev("2026-12-20T08:00Z", "A", "B", odds=line("+100", "+250", "+250", "o3.5", "+130", "-170"))]
    _, fixtures = el.parse_events(events, "EX:x")
    over, under = fixtures[0]["ou_over"], fixtures[0]["ou_under"]
    p = (1 / over) / (1 / over + 1 / under)
    assert 0.55 < p < 0.85          # a 3.5 line that is not even money for over: over 2.5 must be clearly likelier than over 3.5


def test_run_stores_results_and_fixtures_and_is_safe_to_repeat(tmp_path):
    conn = connect(str(tmp_path / "t.db")); init_schema(conn)
    month = {"events": [ev("2026-12-05T08:00Z", "Adelaide", "Perth", 2, 1, done=True),
                        ev("2026-12-20T08:00Z", "Sydney", "Melbourne", odds=line("+140", "+280", "+165"), eid="2")]}

    def fetch(url, headers=None):
        return json.dumps(month if "aus.1" in url else {"events": []})
    n1 = el.run_espn_leagues(conn, fetch, "2026-12-10", months_back=1, leagues={"aus.1": "Australia · A-League"})
    n2 = el.run_espn_leagues(conn, fetch, "2026-12-10", months_back=1, leagues={"aus.1": "Australia · A-League"})
    assert n1[0] == 1 and n1[1] == 1 and n2[0] == 0
    assert conn.execute("SELECT league, home, hg FROM matches").fetchall()[0][0] == "EX:aus.1"
    fx = conn.execute("SELECT home, odds_h FROM fixtures").fetchall()
    assert len(fx) == 1 and fx[0][0] == "Sydney" and fx[0][1] == 2.4
    assert conn.execute("SELECT COUNT(*) FROM fixture_ou").fetchone()[0] == 1


def test_every_result_says_which_season_and_stage_it_belongs_to(tmp_path):
    from scoresense.context import league_table

    def game(day, home, away, year, slug):
        return {**ev(day, home, away, 1, 0, done=True), "season": {"year": year, "type": 1, "slug": slug}}
    conn = connect(str(tmp_path / "t.db")); init_schema(conn)
    conn.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES ('2026-05-02','EX:ned.2','','A','B',1,0)"); conn.commit()      # saved by an older version, without a season
    data = {"ned.2": [game("2026-05-02T18:00Z", "A", "B", 2025, "2025-26-keuken-kampioen-divisie"), game("2026-08-14T18:00Z", "B", "A", 2026, "2026-27-keuken-kampioen-divisie")],
            "gua.1": [game("2026-05-02T18:00Z", "C", "D", 2026, "clausura---finals"), game("2026-08-01T18:00Z", "C", "D", 2026, "apertura")],
            "uefa.champions": [game("2026-08-20T18:00Z", "E", "F", 2026, "playoff-round---first-leg"), game("2026-09-16T18:00Z", "E", "G", 2026, "league-phase")],
            "jpn.1": [game("2026-08-14T10:00Z", "H", "I", 2026, "regular-season")]}
    fetch = lambda url, headers=None: json.dumps({"events": next((v for k, v in data.items() if f"/{k}/" in url and "202612" in url), [])})
    el.run_espn_leagues(conn, fetch, "2026-12-10", months_back=0, leagues=list(data))
    assert {(r[0], r[1]): r[2] for r in conn.execute("SELECT league, date, season FROM matches")} == {
        ("EX:ned.2", "2026-05-02"): "2025", ("EX:ned.2", "2026-08-14"): "2026", ("EX:gua.1", "2026-05-02"): "2026 clausura", ("EX:gua.1", "2026-08-01"): "2026 apertura",
        ("EX:uefa.champions", "2026-08-20"): "2026 playoff-round", ("EX:uefa.champions", "2026-09-16"): "2026 league-phase", ("EX:jpn.1", "2026-08-14"): ""}      # football-data names Japan's seasons
    assert [(t["team"], t["played"]) for t in league_table(conn, "EX:ned.2", "2026-12-10")] == [("B", 1), ("A", 1)]      # this season only
    assert {t["team"] for t in league_table(conn, "EX:uefa.champions", "2026-12-10")} == {"E", "G"}


def test_a_failing_league_is_reported_not_raised(tmp_path):
    conn = connect(str(tmp_path / "t.db")); init_schema(conn)

    def fetch(url, headers=None):
        raise OSError("no network")
    res = el.run_espn_leagues(conn, fetch, "2026-12-10", months_back=0, leagues={"aus.1": "x"})
    assert res[0] == 0 and res[1] == 0 and res[3]


def test_finished_game_removes_its_old_fixture_row(tmp_path):
    conn = connect(str(tmp_path / "t.db")); init_schema(conn)
    conn.execute("INSERT INTO fixtures (date,time,league,home,away) VALUES ('2026-12-05','08:00','EX:aus.1','Adelaide','Perth')")
    fetch = lambda url, headers=None: json.dumps({"events": [ev("2026-12-05T08:00Z", "Adelaide", "Perth", 2, 1, done=True)]})
    el.run_espn_leagues(conn, fetch, "2026-12-10", months_back=0, leagues={"aus.1": "x"})
    assert conn.execute("SELECT COUNT(*) FROM fixtures").fetchone()[0] == 0


def test_league_name_for_screen():
    assert el.league_label("EX:aus.1") == "Australia · A-League"
    assert el.league_label("EX:zzz.9") == "zzz.9"


def test_cups_and_extra_leagues_are_listed_once_and_named():
    from scoresense.espnleagues import LEAGUES, league_label
    for slug in ("uefa.champions", "eng.fa", "caf.champions", "conmebol.libertadores", "ksa.1", "crc.1", "usa.usl.l1"):
        assert slug in LEAGUES and league_label("EX:" + slug) == LEAGUES[slug]
    assert all(" · " in name for name in LEAGUES.values())


def test_zero_filled_shot_stats_are_dropped_as_unknown():
    from scoresense.espnleagues import match_facts
    side = lambda: {"team": {"id": "1"}, "statistics": [{"name": "totalShots", "displayValue": "0"}, {"name": "shotsOnTarget", "displayValue": "0"},
                                                        {"name": "wonCorners", "displayValue": "0"}]}
    sides = {"home": side(), "away": side()}
    f = match_facts({}, sides, 2, 1)
    assert f["sot_h"] is None and f["shots_a"] is None and f["c_h"] is None

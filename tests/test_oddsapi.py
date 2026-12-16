import json

from scoresense.db import connect, init_schema
from scoresense.loader import refresh
from scoresense.oddsapi import parse_events, run_oddsapi
from scoresense.sources import get_setting, load_sources, probe, set_setting


def ev(home, away, when, prices, sport="soccer_uefa_champs_league"):
    books = [{"key": f"b{i}", "markets": [{"key": "h2h", "outcomes": [
        {"name": home, "price": h}, {"name": "Draw", "price": d}, {"name": away, "price": a}]}]} for i, (h, d, a) in enumerate(prices)]
    return {"id": "x", "sport_key": sport, "commence_time": when, "home_team": home, "away_team": away, "bookmakers": books}


FUTURE = "2099-01-10T20:00:00Z"
UCL = json.dumps([ev("Bayern Munich", "Benfica", FUTURE, [(1.5, 4.5, 6.0), (1.7, 4.1, 5.0)]),
                  ev("Old Game", "Started", "2020-01-01T20:00:00Z", [(2, 3, 4)])])


def test_parse_averages_bookmakers_and_skips_games_already_started():
    got = parse_events(UCL, "OA:UEFA Champions League")
    assert [(g["home"], g["date"], g["odds_h"], g["odds_d"], g["odds_a"]) for g in got] == [("Bayern Munich", "2099-01-10", 1.6, 4.3, 5.5)]


def test_parse_leaves_odds_empty_when_a_side_has_no_price():
    only_home = [{"key": "b", "markets": [{"key": "h2h", "outcomes": [{"name": "A", "price": 2.0}]}]}]
    e = ev("A", "B", FUTURE, []); e["bookmakers"] = only_home
    assert parse_events(json.dumps([e]), "E0")[0]["odds_h"] is None


def test_error_reply_is_raised_not_read_as_games():
    try:
        parse_events(json.dumps({"message": "Invalid key"}), "E0")
    except ValueError as err:
        assert "Invalid key" in str(err)
    else:
        raise AssertionError


def db(tmp_path):
    c = connect(str(tmp_path / "t.db")); init_schema(c); return c


def test_no_key_means_no_calls(tmp_path):
    calls = []
    rows, status, errs = run_oddsapi(db(tmp_path), lambda url, headers=None: calls.append(url), "2099-01-01")
    assert rows == [] and calls == [] and "no API key" in status


def test_run_counts_credits_and_never_leaks_the_key(tmp_path):
    c = db(tmp_path); set_setting(c, "oddsapi_key", "SECRETKEY")
    def fetch(url, headers=None):
        if "champs" in url:
            return UCL
        raise RuntimeError(f"500 Server Error for url: {url}")
    rows, status, errs = run_oddsapi(c, fetch, "2099-01-01")
    assert len(rows) == 1 and "7 credits used now" in status and get_setting(c, "oa_calls_2099-01") == "7"
    assert errs and all("SECRETKEY" not in e for e in errs) and "SECRETKEY" not in status


def test_wrong_key_stops_after_one_call(tmp_path):
    c = db(tmp_path); set_setting(c, "oddsapi_key", "BAD"); calls = []
    def fetch(url, headers=None):
        calls.append(url); raise RuntimeError("401 Client Error: Unauthorized for url: " + url)
    rows, status, errs = run_oddsapi(c, fetch, "2099-01-01")
    assert len(calls) == 1 and "BAD" not in "".join(errs)


def test_stops_at_the_monthly_limit(tmp_path):
    c = db(tmp_path); set_setting(c, "oddsapi_key", "K"); set_setting(c, "oa_calls_2099-01", "480"); calls = []
    rows, status, errs = run_oddsapi(c, lambda url, headers=None: calls.append(url) or "[]", "2099-01-01")
    assert calls == [] and "limit" in errs[0]


def test_refresh_saves_games_with_odds_and_merges_with_a_game_we_already_have(tmp_path):
    c = db(tmp_path); set_setting(c, "oddsapi_key", "K")
    c.execute("INSERT INTO fixtures (date,time,league,home,away) VALUES ('2099-01-09','20:00','E0','Man United','Arsenal')")
    c.commit()
    epl = json.dumps([ev("Manchester United", "Arsenal", "2099-01-10T01:00:00Z", [(2.0, 3.5, 3.6)], "soccer_epl")])   # next day in some zones
    fetch = lambda url, headers=None: epl if "soccer_epl" in url else UCL if "champs" in url else "[]"
    src = [s for s in load_sources(c) if s["kind"] == "oddsapi"]
    report = refresh(c, fetch=fetch, sources=src)
    assert c.execute("SELECT COUNT(*) FROM fixtures WHERE home LIKE '%Man%'").fetchone()[0] == 1   # merged, not doubled
    assert c.execute("SELECT odds_h FROM fixtures WHERE home='Man United'").fetchone()[0] == 2.0
    assert c.execute("SELECT odds_h FROM fixtures WHERE league='OA:UEFA Champions League'").fetchone()[0] == 1.6
    assert "credits used" in list(report.status.values())[0]


def test_probe_checks_the_key_without_spending_credits(tmp_path):
    c = db(tmp_path); set_setting(c, "oddsapi_key", "K")
    src = [s for s in load_sources(c) if s["kind"] == "oddsapi"][0]
    sports = json.dumps([{"key": "soccer_epl"}, {"key": "tennis_atp"}])
    assert "1 soccer" in probe(src, fetch=lambda url, headers=None: sports, fetch_conn=c)


def test_old_database_is_cleaned_of_api_football(tmp_path):
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    c.execute("INSERT INTO sources (name,kind,url,enabled,builtin) VALUES ('API-Football','apifootball','x',1,1)")
    c.execute("INSERT INTO fixtures (date,time,league,home,away) VALUES ('2099-01-01','1','AF:UEFA Champions League','A','B')")
    c.commit(); init_schema(c)
    assert not [s for s in load_sources(c) if s["name"] == "API-Football"]
    assert c.execute("SELECT COUNT(*) FROM fixtures WHERE league LIKE 'AF:%'").fetchone()[0] == 0

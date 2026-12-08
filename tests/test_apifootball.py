import json

from scoresense.apifootball import parse_fixtures, parse_prediction, run_apifootball
from scoresense.db import connect, init_schema
from scoresense.sources import get_setting, set_setting

FIX = json.dumps({"response": [
    {"fixture": {"id": 11, "date": "2099-01-10T21:00:00+00:00", "status": {"short": "NS"}},
     "league": {"id": 2, "name": "UEFA Champions League", "country": "World"},
     "teams": {"home": {"name": "Barcelona"}, "away": {"name": "Manchester City"}}},
    {"fixture": {"id": 12, "date": "2099-01-10T20:00:00+00:00", "status": {"short": "NS"}},
     "league": {"id": 39, "name": "Premier League", "country": "England"},
     "teams": {"home": {"name": "Arsenal"}, "away": {"name": "Chelsea"}}},
    {"fixture": {"id": 13, "date": "2099-01-10T20:00:00+00:00", "status": {"short": "NS"}},
     "league": {"id": 71, "name": "Serie A", "country": "Brazil"},
     "teams": {"home": {"name": "Flamengo"}, "away": {"name": "Santos"}}},
    {"fixture": {"id": 14, "date": "2099-01-10T18:00:00+00:00", "status": {"short": "FT"}},
     "league": {"id": 94, "name": "Primeira Liga", "country": "Portugal"},
     "teams": {"home": {"name": "Porto"}, "away": {"name": "Braga"}}},
    {"fixture": {"id": 15, "date": "2099-01-10T19:30:00+00:00", "status": {"short": "NS"}},
     "league": {"id": 218, "name": "Bundesliga", "country": "Austria"},
     "teams": {"home": {"name": "Salzburg"}, "away": {"name": "Sturm Graz"}}}]})
PRED = json.dumps({"response": [{"predictions": {
    "winner": {"name": "Barcelona"}, "advice": "Double chance : Barcelona or draw",
    "under_over": "+2.5", "percent": {"home": "45%", "draw": "35%", "away": "20%"}}}]})


def test_parse_keeps_unplayed_european_games_outside_our_own_leagues():
    got = parse_fixtures(FIX)
    assert [(g["id"], g["home"], g["league"]) for g in got] == [
        (11, "Barcelona", "AF:UEFA Champions League"), (15, "Salzburg", "AF:Austria · Bundesliga")]
    # Premier League is covered by our own model, Brazil is not Europe, and the finished game is skipped


def test_parse_prediction_turns_percent_text_into_chances():
    p = parse_prediction(PRED)
    assert (p["p_h"], p["p_d"], p["p_a"]) == (0.45, 0.35, 0.20) and "Barcelona or draw" in p["advice"] and p["over25"] is True
    assert parse_prediction(json.dumps({"response": []})) is None


def conn():
    c = connect(":memory:")
    init_schema(c)
    return c


def test_without_a_key_nothing_is_downloaded_and_status_says_so():
    c = conn()
    calls = []
    status = run_apifootball(c, lambda url, headers=None: calls.append(url) or FIX, today="2099-01-10", days=1)
    assert "key" in status.lower() and not calls


def test_run_saves_fixtures_then_predictions_and_counts_calls():
    c = conn()
    set_setting(c, "apifootball_key", "SECRET")

    def fetch(url, headers=None):
        assert headers == {"x-apisports-key": "SECRET"}
        return PRED if "predictions" in url else FIX
    status = run_apifootball(c, fetch, today="2099-01-10", days=1)
    assert c.execute("SELECT COUNT(*) FROM fixtures WHERE league LIKE 'AF:%'").fetchone()[0] == 2
    assert c.execute("SELECT p_h FROM api_pred WHERE fixture_id=11").fetchone()[0] == 0.45
    assert int(get_setting(c, "af_calls_2099-01-10")) == 1 + 2 and "2 matches" in status   # 1 fixtures call + 2 predictions


def test_daily_limit_stops_calls():
    c = conn()
    set_setting(c, "apifootball_key", "K")
    set_setting(c, "af_calls_2099-01-10", "95")
    calls = []
    run_apifootball(c, lambda url, headers=None: calls.append(url) or FIX, today="2099-01-10", days=1)
    assert len(calls) <= 5

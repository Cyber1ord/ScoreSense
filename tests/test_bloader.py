import json
import os

from scoresense import bloader
from scoresense.db import connect, init_schema

D = os.path.join(os.path.dirname(__file__), "data")
ESPN = json.load(open(os.path.join(D, "espn_schedule_sample.json")))
EURO = json.load(open(os.path.join(D, "euro_sample.json")))


def test_espn_events_keep_finished_games_only_with_us_evening_date():
    rows = bloader.parse_espn(ESPN["events"], "NBA")
    assert len(rows) == 2                                      # the unplayed game is left out
    r = rows[0]
    assert (r["home"], r["away"], r["hp"], r["ap"], r["league"]) == ("Atlanta Hawks", "Toronto Raptors", 118, 138, "NBA")
    assert r["date"] == "2025-10-22"                           # 23:30 UTC is still the 22nd in the US


def test_euroleague_feed_keeps_played_games_with_scores():
    rows = bloader.parse_euro(EURO["data"], "EuroCup")
    assert len(rows) == 2 and rows[0]["home"] == "Maxima Roma" and (rows[0]["hp"], rows[0]["ap"]) == (97, 75)
    assert rows[0]["date"] == "2026-12-09"


def test_save_is_idempotent_and_run_reports_per_league(tmp_path):
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    calls = []

    def fake(url, headers=None):
        calls.append(url)
        if "euroleague" in url:
            return json.dumps(EURO)
        if url.endswith("/teams?limit=50"):
            return json.dumps({"sports": [{"leagues": [{"teams": [{"team": {"id": "1"}}]}]}]})
        return json.dumps(ESPN)
    rows, status, errs = bloader.run_bball(c, fake, "2026-12-10", seasons=1, leagues=("WNBA", "EuroCup"))
    assert not errs and "WNBA" in status and "EuroCup" in status
    bloader.save(c, rows); bloader.save(c, rows)
    assert c.execute("SELECT COUNT(*) FROM bb_games").fetchone()[0] == len(rows) == 4
    assert any("/teams/1/schedule?season=" in u for u in calls)


def test_ncaa_scoreboard_days_and_parsing(tmp_path):
    import json
    from scoresense import bloader
    from scoresense.db import connect, init_schema
    day = {"events": [{"date": "2025-12-08T17:00Z", "status": {"type": {"completed": True}},
                       "competitions": [{"competitors": [{"homeAway": "home", "score": "121", "team": {"displayName": "Kennesaw State Owls"}},
                                                         {"homeAway": "away", "score": "66", "team": {"displayName": "Southern Wesleyan Warriors"}}]}]},
                      {"date": "2025-12-08T19:00Z", "status": {"type": {"completed": False}},
                       "competitions": [{"competitors": [{"homeAway": "home", "score": "0", "team": {"displayName": "A"}},
                                                         {"homeAway": "away", "score": "0", "team": {"displayName": "B"}}]}]}]}
    assert bloader.parse_scoreboard(day, "NCAA") == [{"date": "2025-12-08", "league": "NCAA", "home": "Kennesaw State Owls",
                                                       "away": "Southern Wesleyan Warriors", "hp": 121, "ap": 66}]
    days = bloader.days_to_read("NCAA", "2026-12-10", {"2026-12-05"}, {"2026-12-04"}, max_days=500)
    assert days[0] == "2026-12-09" and "2026-12-05" not in days and "2026-12-04" not in days and "2026-12-03" in days
    assert min(days) == "2026-11-01"                             # this season only: last season is known from its final strengths
    c = connect(str(tmp_path / "n.db")); init_schema(c)
    calls = []
    fetch = lambda url, headers=None: (calls.append(url), json.dumps(day))[1]
    rows, errs, left = bloader.run_daily(c, fetch, "2026-12-10", "NCAA", max_days=5)
    assert len(calls) == 7 and errs == [] and left > 0           # five past days, today and tomorrow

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
    rows, status, errs = bloader.run_bball(c, fake, "2026-12-10", seasons=1, leagues=("NBA", "EuroCup"))
    assert not errs and "NBA" in status and "EuroCup" in status
    bloader.save(c, rows); bloader.save(c, rows)
    assert c.execute("SELECT COUNT(*) FROM bb_games").fetchone()[0] == len(rows) == 4
    assert any("/teams/1/schedule?season=" in u for u in calls)

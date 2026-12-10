import json

from scoresense import fpl
from scoresense.db import connect, init_schema

DATA = {"teams": [{"id": 1, "name": "Arsenal"}, {"id": 2, "name": "Man Utd"}],
        "elements": [{"team": 1, "web_name": "Saka", "status": "d", "chance_of_playing_next_round": 50, "news": "Knock", "total_points": 120, "minutes": 1500},
                     {"team": 1, "web_name": "Fit", "status": "a", "total_points": 5, "minutes": 10},
                     {"team": 2, "web_name": "Bruno", "status": "i", "chance_of_playing_next_round": 0, "news": "Hamstring", "total_points": 90, "minutes": 1300},
                     {"team": 2, "web_name": "Bench", "status": "i", "chance_of_playing_next_round": 0, "news": "", "total_points": 0, "minutes": 0}]}


def test_only_flagged_players_with_minutes_are_news(tmp_path):
    c = connect(str(tmp_path / "f.db")); init_schema(c)
    for h in ("Arsenal", "Man United"):
        c.execute("INSERT INTO matches(date,league,season,home,away,hg,ag) VALUES ('2025-01-01','E0','s',?,'X',1,0)", (h,))
    n, errs = fpl.run_fpl(c, lambda url, headers=None: json.dumps(DATA), "2026-12-10")
    assert n == 3 and errs == []
    assert [x["player"] for x in fpl.team_news(c, "Man United")] == ["Bruno"]      # club name mapped; unused squad player left out
    assert fpl.team_news(c, "Arsenal")[0]["status"] == "d"
    n2, e2 = fpl.run_fpl(c, lambda url, headers=None: (_ for _ in ()).throw(RuntimeError("down")), "2026-12-11")
    assert n2 == 0 and e2 and len(fpl.team_news(c, "Arsenal")) == 1                  # a failed download keeps the old list

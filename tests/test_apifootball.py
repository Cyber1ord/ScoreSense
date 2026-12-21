import datetime as dt
import json

import pytest

from scoresense import apifootball as af
from scoresense.db import connect, init_schema
from scoresense.sources import seed_builtin, set_setting


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_schema(c)
    seed_builtin(c)
    return c


TODAY = "2026-12-16"
NOW = dt.datetime(2026, 12, 16, 17, 0, tzinfo=dt.timezone.utc)


def _game(conn, date, home, away, table="fixtures"):
    if table == "fixtures":
        conn.execute("INSERT OR IGNORE INTO fixtures (date,time,league,home,away) VALUES (?,?,?,?,?)", (date, "20:00", "E0", home, away))
    else:
        conn.execute("INSERT OR IGNORE INTO matches (date,league,season,home,away,hg,ag) VALUES (?,?,?,?,?,?,?)", (date, "E0", "2627", home, away, 1, 0))
    conn.commit()


def _fx(fid, day, home, away, hid, aid, status="NS", hour=20, league="Premier League"):
    return {"fixture": {"id": fid, "date": f"{day}T{hour:02d}:00:00+00:00", "status": {"short": status}}, "league": {"name": league},
            "teams": {"home": {"id": hid, "name": home}, "away": {"id": aid, "name": away}}}


def _inj(fid, tid, team, pid, name, kind="Missing Fixture", reason="Knee Injury"):
    return {"player": {"id": pid, "name": name, "type": kind, "reason": reason}, "team": {"id": tid, "name": team}, "fixture": {"id": fid}}


def _xi(tid, team, ids):
    return {"team": {"id": tid, "name": team}, "formation": "4-3-3", "startXI": [{"player": {"id": i, "name": f"P{i}"}} for i in ids]}


class Fake:
    """A stand-in for the provider: path -> list or callable(params) -> list."""

    def __init__(self, routes, errors=None):
        self.routes, self.errors, self.calls = routes, errors or {}, []

    def __call__(self, url, headers=None):
        assert headers["x-apisports-key"] == "KEY"
        path = url.split("api-sports.io/")[1].split("?")[0]
        params = dict(p.split("=") for p in url.split("?")[1].split("&")) if "?" in url else {}
        self.calls.append((path, params))
        if path in self.errors:
            return json.dumps({"errors": self.errors[path], "response": []})
        r = self.routes.get(path, [])
        r = r(params) if callable(r) else r
        return json.dumps({"errors": [], "response": r})


def _routes(day=TODAY):
    return {"fixtures": lambda p: [_fx(1, p["date"], "Manchester United", "Arsenal", 33, 42)] if p["date"] == day else [],
            "injuries": lambda p: [_inj(1, 33, "Manchester United", 7, "Star One"), _inj(1, 33, "Manchester United", 8, "Doubt Two", "Questionable"),
                                   _inj(1, 42, "Arsenal", 9, "Bench Three")] if p["date"] == day else [],
            "fixtures/lineups": lambda p: [_xi(33, "Manchester United", range(1, 12)), _xi(42, "Arsenal", range(21, 32))]}


def test_run_without_key_says_so(conn):
    n, status, errs = af.run(conn, Fake({}), TODAY, "", NOW)
    assert n == 0 and "needs a free API-Football key" in status


def test_collects_games_injuries_and_lineups_under_the_apps_team_names(conn):
    _game(conn, TODAY, "Man United", "Arsenal")
    fake = Fake(_routes())
    n, status, errs = af.run(conn, fake, TODAY, "KEY", NOW)
    assert not errs and n >= 2
    fx = conn.execute("SELECT * FROM af_fixtures").fetchone()
    assert (fx["app_home"], fx["app_away"]) == ("Man United", "Arsenal")
    assert conn.execute("SELECT COUNT(*) FROM af_injuries").fetchone()[0] == 3
    assert conn.execute("SELECT COUNT(*) FROM af_lineups").fetchone()[0] == 0          # kick-off is hours away: the lineup is not asked for yet
    assert "1 games matched" in status and "requests used today" in status
    assert af.used_today(conn, TODAY) == len(fake.calls)


def test_games_the_app_does_not_list_are_not_saved(conn):
    n, status, _ = af.run(conn, Fake(_routes()), TODAY, "KEY", NOW)
    assert conn.execute("SELECT COUNT(*) FROM af_fixtures").fetchone()[0] == 0 and conn.execute("SELECT COUNT(*) FROM af_injuries").fetchone()[0] == 0


def test_lineups_are_read_for_started_games_and_kept_as_history(conn):
    _game(conn, TODAY, "Man United", "Arsenal")
    late = dt.datetime(2026, 12, 16, 22, 0, tzinfo=dt.timezone.utc)      # the game has started
    fake = Fake(_routes())
    af.run(conn, fake, TODAY, "KEY", late)
    assert conn.execute("SELECT COUNT(*) FROM af_lineups").fetchone()[0] == 2
    before = len(fake.calls)
    af.run(conn, fake, TODAY, "KEY", late)                                # asked once: the saved lineup is not requested again
    assert not [c for c in fake.calls[before:] if c[0] == "fixtures/lineups"]


def test_lineup_not_published_is_retried_only_a_few_times(conn):
    _game(conn, TODAY, "Man United", "Arsenal")
    late = dt.datetime(2026, 12, 16, 22, 0, tzinfo=dt.timezone.utc)
    routes = _routes()
    routes["fixtures/lineups"] = []
    fake = Fake(routes)
    for _ in range(5):
        af.run(conn, fake, TODAY, "KEY", late)
    assert len([c for c in fake.calls if c[0] == "fixtures/lineups"]) == 3


def test_daily_budget_is_respected(conn):
    _game(conn, TODAY, "Man United", "Arsenal")
    af.ensure(conn)
    conn.execute("INSERT INTO af_calls VALUES (?,?)", (TODAY, af.BUDGET))
    fake = Fake(_routes())
    n, status, errs = af.run(conn, fake, TODAY, "KEY", NOW)
    assert fake.calls == [] and "budget" in status


def test_provider_quota_and_plan_messages_are_shown_in_plain_words(conn):
    _game(conn, TODAY, "Man United", "Arsenal")
    fake = Fake(_routes(), errors={"fixtures": {"requests": "You have reached the request limit for the day"}})
    n, status, errs = af.run(conn, fake, TODAY, "KEY", NOW)
    assert "request limit" in status
    fake2 = Fake(_routes(), errors={"fixtures": {"plan": "Free plans do not have access to this date, try from 2026-12-15 to 2026-12-17."}})
    _, status2, _ = af.run(conn, fake2, TODAY, "KEY", NOW)
    assert "free plan does not reach" in status2 and status2.startswith("blocked by the free plan")


def test_injury_snapshots_keep_history_by_day(conn):
    _game(conn, TODAY, "Man United", "Arsenal")
    af.run(conn, Fake(_routes()), "2026-12-15", "KEY", NOW - dt.timedelta(days=1))        # the day before the game: it is 'tomorrow'
    routes = _routes()
    routes["injuries"] = lambda p: [_inj(1, 33, "Manchester United", 7, "Star One")] if p["date"] == TODAY else []      # news changed overnight
    af.run(conn, Fake(routes), TODAY, "KEY", NOW)
    snaps = {r[0]: r[1] for r in conn.execute("SELECT snap, COUNT(*) FROM af_injuries GROUP BY snap")}
    assert snaps == {"2026-12-15": 3, TODAY: 1}                                           # both days' lists are kept, as they were


def _history(conn, team_id, games, ids_each):
    for i in range(games):
        conn.execute("INSERT INTO af_lineups VALUES (?,?,?,?,?,?,?,?)", (900 + i + team_id, team_id, "T", f"2026-11-{10 + i:02d}T15:00:00+00:00", "4-4-2",
                                                                          json.dumps(ids_each), "[]", "x"))


def test_a_missing_player_counts_as_key_only_when_he_is_a_regular_starter(conn):
    _game(conn, TODAY, "Man United", "Arsenal")
    af.run(conn, Fake(_routes()), TODAY, "KEY", NOW)
    n0 = af.news_for(conn, TODAY, "Man United", "Arsenal")
    assert n0["source"] == "API-Football" and n0["home_n"] == 0 and n0["away_n"] == 0 and "still building" in n0["note"]
    assert n0["home_out"] == ["Star One (Knee Injury)"] and n0["away_out"] == ["Bench Three (Knee Injury)"]      # the doubtful player is not counted as out
    _history(conn, 33, 4, [7, 1, 2, 3, 4, 5, 6, 10, 11, 12, 13])      # Star One (7) starts every game
    _history(conn, 42, 4, [21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31])      # Bench Three (9) never does
    n1 = af.news_for(conn, TODAY, "Man United", "Arsenal")
    assert (n1["home_n"], n1["away_n"]) == (1, 0) and "regular starters" in n1["note"]


def test_signals_are_logged_before_kickoff_only_and_never_for_uncovered_games(conn):
    _game(conn, TODAY, "Man United", "Arsenal")
    af.run(conn, Fake(_routes()), TODAY, "KEY", NOW)
    assert conn.execute("SELECT value FROM sig_log WHERE feat='af_out_diff'").fetchone()[0] == 0.0      # away 1 out, home 1 out
    conn.execute("DELETE FROM sig_log")
    af.log_signals(conn, dt.datetime(2026, 12, 16, 23, 0, tzinfo=dt.timezone.utc))                          # after kick-off: nothing is logged
    assert conn.execute("SELECT COUNT(*) FROM sig_log").fetchone()[0] == 0
    _game(conn, TODAY, "Chelsea", "Fulham")
    routes = _routes()
    base = routes["fixtures"]
    routes["fixtures"] = lambda p: base(p) + ([_fx(2, TODAY, "Chelsea", "Fulham", 49, 36, league="Some Other League")] if p["date"] == TODAY else [])
    af.run(conn, Fake(routes), "2026-12-17", "KEY", NOW)
    assert not conn.execute("SELECT 1 FROM sig_log WHERE home='Chelsea'").fetchone()                       # that league was never listed: not covered, not 'zero out'


def test_rotation_counts_starters_changed_since_the_previous_saved_game(conn):
    _game(conn, TODAY, "Man United", "Arsenal")
    af.run(conn, Fake(_routes()), TODAY, "KEY", NOW)
    fid = 1
    conn.execute("INSERT INTO af_lineups VALUES (?,?,?,?,?,?,?,?)", (fid, 33, "MU", "2026-12-16T20:00:00+00:00", "", json.dumps(list(range(1, 12))), "[]", "x"))
    conn.execute("INSERT INTO af_lineups VALUES (?,?,?,?,?,?,?,?)", (fid, 42, "AR", "2026-12-16T20:00:00+00:00", "", json.dumps(list(range(21, 32))), "[]", "x"))
    conn.execute("INSERT INTO af_lineups VALUES (?,?,?,?,?,?,?,?)", (50, 33, "MU", "2026-12-10T20:00:00+00:00", "", json.dumps(list(range(1, 12))), "[]", "x"))
    conn.execute("INSERT INTO af_lineups VALUES (?,?,?,?,?,?,?,?)", (51, 42, "AR", "2026-12-10T20:00:00+00:00", "", json.dumps(list(range(25, 36))), "[]", "x"))
    assert af.rotation(conn, fid, 33, "2026-12-16T20:00:00+00:00") == 0 and af.rotation(conn, fid, 42, "2026-12-16T20:00:00+00:00") == 4
    af.log_signals(conn, NOW)
    assert conn.execute("SELECT value FROM sig_log WHERE feat='af_rot_diff'").fetchone()[0] == 4.0


def test_these_signals_are_candidates_for_my_model_and_never_for_the_market_line():
    from scoresense import residual
    assert "af_out_diff" in residual.LOGGED and "af_rot_diff" in residual.LOGGED     # tested one by one, admitted only on their own proof
    st = residual.evaluate(None, [])
    assert st["live"] is False and st["features"] == []                              # nothing proven: the correction does not exist


def test_probe_reports_plan_and_usage_and_key_never_in_the_text(conn):
    fetch = lambda url, headers=None: json.dumps({"errors": [], "response": {"subscription": {"plan": "Free"}, "requests": {"current": 12, "limit_day": 100}}})
    assert "plan Free, 12 of 100" in af.probe(conn, fetch, "KEY", TODAY)
    assert af.probe(conn, fetch, "", TODAY).startswith("needs a free API-Football key")


# ---- Serper and OpenRouter in the news check ----

def test_injury_lists_are_not_saved_for_games_that_have_kicked_off(conn):
    _game(conn, TODAY, "Man United", "Arsenal")
    af.ensure(conn)
    af.save_fixtures(conn, [_fx(1, TODAY, "Manchester United", "Arsenal", 33, 42, hour=20)], TODAY)
    items = [_inj(1, 33, "Manchester United", 7, "Star One")]
    assert af.save_injuries(conn, items, TODAY, dt.datetime(2026, 12, 16, 20, 30, tzinfo=dt.timezone.utc)) == 0      # 20:30: the 20:00 game is under way
    assert af.save_injuries(conn, items, TODAY, dt.datetime(2026, 12, 16, 12, 0, tzinfo=dt.timezone.utc)) == 1

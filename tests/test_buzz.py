import json

import pytest

from scoresense import buzz
from scoresense.db import connect, init_schema

NOW = "2026-12-20T08:00:00+00:00"


@pytest.fixture
def conn(tmp_path):
    c = connect(str(tmp_path / "t.db"))
    init_schema(c)
    return c


def reply(*vals):
    return json.dumps({"timeline": [{"series": "Average Tone", "data": [{"date": f"2026122{i}T000000Z", "value": v} for i, v in enumerate(vals)]}]})


def fixture(conn, home="Arsenal", away="Wolves", day="2026-12-20", time="17:30", league="E0"):
    conn.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES (?,?,?,?,?)", (day, time, league, home, away))


def test_tone_is_the_average_of_the_feed_and_bad_replies_give_none():
    assert buzz.tone("Arsenal", lambda url: reply(-2.0, 0.0, 2.0, 4.0)) == (1.0, 4)
    assert buzz.tone("Arsenal", lambda url: "") is None
    assert buzz.tone("Arsenal", lambda url: "Your query was too short") is None
    assert buzz.tone("Arsenal", lambda url: json.dumps({"timeline": []})) is None


def test_the_query_names_the_team_as_a_phrase_and_asks_for_english_football_news():
    seen = []
    buzz.tone("Man City", lambda url: (seen.append(url), reply(1.0))[1])
    assert "%22Manchester%20City%22" in seen[0] and "timelinetone" in seen[0] and "sourcelang" in seen[0]


def test_run_logs_both_teams_before_kick_off_once_per_day_and_changes_no_chance(conn):
    fixture(conn)
    fixture(conn, "Late", "Later", time="23:00")
    calls = []
    get = lambda url: (calls.append(url), reply(1.0, 3.0) if "Arsenal" in url else reply(-1.0, -3.0))[1]
    n, status, errs = buzz.run(conn, get, "2026-12-20", now="2026-12-20T09:00:00+00:00", sleep=lambda s: None)
    r = conn.execute("SELECT home, away, h_tone, a_tone, h_n, a_n FROM buzz_log WHERE home='Arsenal'").fetchone()
    assert n == 2 and tuple(r) == ("Arsenal", "Wolves", 2.0, -2.0, 2, 2) and errs == []
    buzz.run(conn, get, "2026-12-20", now="2026-12-20T09:00:00+00:00", sleep=lambda s: None)
    assert len(calls) == 4      # 2 games x 2 teams, and nothing re-asked the same day


def test_a_game_that_has_started_is_never_logged(conn):
    fixture(conn, time="07:00")
    n, _, _ = buzz.run(conn, lambda url: reply(1.0), "2026-12-20", now=NOW.replace("08:00", "09:00"), sleep=lambda s: None)
    assert n == 0 and conn.execute("SELECT COUNT(*) FROM buzz_log").fetchone()[0] == 0


def test_a_failing_feed_stops_after_three_errors_and_keeps_what_it_has(conn):
    for i in range(5):
        fixture(conn, f"H{i}", f"A{i}")
    def bad(url):
        raise OSError("blocked")
    n, status, errs = buzz.run(conn, bad, "2026-12-20", now="2026-12-20T09:00:00+00:00", sleep=lambda s: None)
    assert n == 0 and len(errs) == 3


def finished(conn, h, a, hg, ag, closing=(2.0, 3.5, 4.0), day="2026-12-20"):
    conn.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a) VALUES (?,?,?,?,?,?,?,?,?,?)",
                 (day, "E0", "2026", h, a, hg, ag, *closing))


def test_the_check_compares_mood_with_what_the_market_missed_and_waits_for_enough_games(conn):
    buzz.ensure(conn)
    for i in range(6):
        conn.execute("INSERT INTO buzz_log VALUES (?,?,?,?,?,?,?,?)", ("2026-12-20", f"H{i}", f"A{i}", 2.0 if i % 2 else -2.0, 0.0, 3, 3, "2026-12-20"))
        finished(conn, f"H{i}", f"A{i}", 2 if i % 2 else 0, 0 if i % 2 else 2)
    ev = buzz.evaluate(conn)
    assert ev["n"] == 6 and ev["corr"] > 0.9 and ev["waiting"] == 0
    html = buzz.card(conn)
    assert "Too few to judge" in html and str(buzz.MIN_JUDGE) in html


def test_the_card_explains_itself_when_nothing_is_logged(conn):
    assert "Nothing logged yet" in buzz.card(conn)


def test_the_source_is_registered_and_the_card_shows_on_the_model_report(tmp_path):
    from scoresense import modelreport, sources
    from scoresense.sources import load_sources
    c = connect(str(tmp_path / "r.db"))
    init_schema(c)
    sources.seed_builtin(c)
    gd = [s for s in load_sources(c) if s["kind"] == "gdelt"]
    assert len(gd) == 1 and gd[0]["enabled"]
    assert "Does news mood add anything?" in modelreport.render(c, "vs", lambda x: x)


def test_the_test_button_asks_the_feed_and_explains_a_busy_or_odd_answer():
    assert buzz.probe(lambda url: reply(-1.0, 1.0)).startswith("OK: GDELT answers (2 readings")
    assert "Your query was" in buzz.probe(lambda url: "Your query was too short")

    def busy(url):
        raise OSError("429 Client Error: Too Many Requests")
    assert "Try again in a minute" in buzz.probe(busy)


def test_short_feed_names_become_newspaper_names():
    assert [buzz.news_name(t) for t in ("Nott'm Forest", "Man United", "Arsenal", "Ath Madrid", "Paris SG", "Napoli", "Inter")] == ["Nottingham Forest", "Manchester United", "Arsenal", "Atletico Madrid", "Paris Saint-Germain", "Napoli", "Inter Milan"]


def test_a_request_turned_away_once_is_asked_again(conn):
    fixture(conn)
    calls = []

    def get(url):
        calls.append(url)
        if len(calls) == 1:
            raise OSError("429 Client Error: Too Many Requests")
        return reply(1.0)
    n, _, errs = buzz.run(conn, get, "2026-12-20", now="2026-12-20T09:00:00+00:00", sleep=lambda s: None)
    assert n >= 1 and errs == []


def test_the_mood_is_read_after_the_refresh_not_during_it(conn):
    from scoresense import loader
    from scoresense.sources import load_sources
    asked = []
    loader.refresh(conn, sources=[s for s in load_sources(conn) if s["kind"] == "gdelt"], fetch=lambda url, headers=None: asked.append(url) or "")
    assert asked == []
    conn.execute("DELETE FROM fixtures"); conn.commit()
    assert loader.run_mood(conn, lambda url: reply(1.0), "2026-12-20") == 0
    assert conn.execute("SELECT last_status FROM sources WHERE kind='gdelt'").fetchone()[0].startswith("News mood saved for 0 games")
    conn.execute("UPDATE sources SET enabled=0 WHERE kind='gdelt'")
    assert loader.run_mood(conn, lambda url: reply(1.0), "2026-12-20") is None


def test_every_built_in_source_has_a_working_test_button(conn):
    from scoresense.sources import load_sources, probe
    for s in load_sources(conn):
        assert "unknown source type" not in probe(s, fetch=lambda url, headers=None: "{}", fetch_conn=conn), s["kind"]

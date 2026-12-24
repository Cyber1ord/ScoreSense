import pytest

from scoresense.context import league_table, next_games, rest_days, team_profile
from scoresense.db import connect, init_schema

TODAY = "2025-01-10"


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_schema(c)
    rows = [  # date, season, home, away, hg, ag
        ("2024-01-01", "2324", "A", "B", 9, 0),   # old season: must not count in the table
        ("2025-01-01", "2425", "A", "B", 2, 0),
        ("2025-01-08", "2425", "C", "A", 1, 1),
        ("2025-01-15", "2425", "B", "C", 0, 3),   # after TODAY: must not count
    ]
    for d, s, h, a, hg, ag in rows:
        c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES (?,?,?,?,?,?,?,?,?,?,?)", (d, "E0", s, h, a, hg, ag, None, None, None, None))
    c.executemany("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", [
        ("2025-01-12", "15:00", "E0", "A", "B", None, None, None),
        ("2025-01-19", "15:00", "E0", "C", "A", None, None, None),
        ("2025-01-05", "15:00", "E0", "A", "C", None, None, None),   # in the past: excluded
    ])
    c.commit()
    return c


def test_rest_days_counts_from_last_match_before_the_date(conn):
    assert rest_days(conn, "A", TODAY) == 2
    assert rest_days(conn, "Nobody", TODAY) is None


def test_next_games_are_upcoming_soonest_first_with_side(conn):
    games = next_games(conn, "A", TODAY)
    assert [(g["date"], g["opponent"], g["home"]) for g in games] == [("2025-01-12", "B", True), ("2025-01-19", "C", False)]


def test_league_table_current_season_only_and_ranked(conn):
    table = league_table(conn, "E0", TODAY)
    by = {t["team"]: t for t in table}
    assert (by["A"]["played"], by["A"]["pts"], by["A"]["gd"]) == (2, 4, 2)
    assert (by["C"]["played"], by["C"]["pts"], by["C"]["gd"]) == (1, 1, 0)
    assert (by["B"]["played"], by["B"]["pts"], by["B"]["gd"]) == (1, 0, -2)
    assert [t["team"] for t in table] == ["A", "C", "B"] and [t["pos"] for t in table] == [1, 2, 3]


def test_league_table_empty_for_unknown_league(conn):
    assert league_table(conn, "ZZ", TODAY) == []


def test_team_profile_pulls_it_together(conn):
    p = team_profile(conn, "A", TODAY)
    assert p["league"] == "E0" and p["pos"] == 1 and p["pts"] == 4 and p["played"] == 2
    assert p["rest_days"] == 2 and p["form"] == ["D", "W", "W"]  # form crosses seasons: includes the old 9-0
    assert p["home"] == {"w": 1, "d": 0, "l": 0, "gf": 2, "ga": 0}
    assert p["away"] == {"w": 0, "d": 1, "l": 0, "gf": 1, "ga": 1}
    assert len(p["next"]) == 2


def test_team_profile_unknown_team_is_safe(conn):
    p = team_profile(conn, "Nobody", TODAY)
    assert p["pos"] is None and p["rest_days"] is None and p["form"] == [] and p["next"] == []


def test_a_club_spelled_two_ways_is_one_club(conn):
    """ESPN's cups say "Wolverhampton Wanderers", the league says "Wolves": rest days, form and the profile must see all its games."""
    conn.execute("INSERT INTO espn_names VALUES ('Alpha Athletic', 'A')")
    conn.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES ('2025-01-04','EX:eng.fa','2024 third-round','Alpha Athletic','Z',0,1)"); conn.commit()
    assert rest_days(conn, "Alpha Athletic", "2025-01-10") == rest_days(conn, "A", "2025-01-10") == 2 and rest_days(conn, "A", "2025-01-07") == 3
    p, q = team_profile(conn, "Alpha Athletic", TODAY), team_profile(conn, "A", TODAY)
    assert p["form"] == q["form"] == ["D", "L", "W", "W"] and p["league"] == q["league"] == "E0" and p["pos"] == q["pos"] == 1 and p["home"] == q["home"] == {"w": 1, "d": 0, "l": 0, "gf": 2, "ga": 0}
    assert [g["opponent"] for g in next_games(conn, "Alpha Athletic", TODAY)] == ["B", "C"]

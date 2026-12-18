import pytest

from scoresense import gradelog
from scoresense.db import connect, init_schema


@pytest.fixture
def conn(tmp_path):
    c = connect(str(tmp_path / "t.db"))
    init_schema(c)
    return c


@pytest.mark.parametrize("label,hg,ag,won", [
    ("Home win", 2, 1, True), ("Home win", 1, 1, False), ("Away win", 0, 1, True),
    ("Home or draw", 1, 1, True), ("Home or draw", 0, 2, False), ("Draw or away", 2, 2, True), ("Home or away", 1, 1, False),
    ("Home team to score", 1, 0, True), ("Home team to score", 0, 3, False), ("Away team to score", 0, 1, True),
    ("Over 1.5 goals", 1, 1, True), ("Over 1.5 goals", 1, 0, False),
    ("Both halves under 1.5: No", 2, 2, None), ("Win with 1UP", 2, 0, None)])
def test_football_labels_are_graded_from_the_final_score_and_unknown_ones_are_not(label, hg, ag, won):
    assert gradelog.leg_won(label, hg, ag) is won


def test_grades_are_saved_once_then_scored_when_the_game_finishes(conn):
    gradelog.log(conn, "2026-12-18", "A", "B", "Home or draw", "football", 0.90, "A", 91.0)
    gradelog.log(conn, "2026-12-18", "A", "B", "Home or draw", "football", 0.90, "A", 91.0)                 # adding it again changes nothing
    gradelog.log(conn, "2026-12-18", "C", "D", "Home win", "football", 0.60, "D", 50.0)
    gradelog.log(conn, "2026-12-18", "E", "F", "Home win", "basketball", 0.70, "C", 65.0)                   # basketball is not graded here
    conn.execute("INSERT INTO matches (date, home, away, hg, ag, league) VALUES ('2026-12-18','A','B',0,2,'X')")   # away win: the A pick loses
    conn.execute("INSERT INTO matches (date, home, away, hg, ag, league) VALUES ('2026-12-18','C','D',1,0,'X')")   # home win: the D pick wins
    conn.commit()
    t = gradelog.table(conn)
    assert t["A"] == {"n": 1, "won": 0, "p": 0.90} and t["D"] == {"n": 1, "won": 1, "p": 0.60}
    assert "B" not in t and "C" not in t and gradelog.pending(conn) == 0
    html = gradelog.card(conn)
    assert "Do the grades hold up" in html and "1 of 1" in html


def test_card_says_so_when_nothing_has_finished_yet(conn):
    assert "No graded legs yet" in gradelog.card(conn)
    gradelog.log(conn, "2999-01-01", "A", "B", "Home win", "football", 0.8, "B", 80.0)
    conn.commit()
    assert "1 leg" in gradelog.card(conn) and "waiting" in gradelog.card(conn)

import json

import pytest

from scoresense import shufflelog
from scoresense.db import connect, init_schema


@pytest.fixture
def conn(tmp_path):
    c = connect(str(tmp_path / "t.db"))
    init_schema(c)
    c.executescript("CREATE TABLE IF NOT EXISTS bb_games (date TEXT, league TEXT, home TEXT, away TEXT, hp INTEGER, ap INTEGER, UNIQUE(date, home, away));")
    return c


def leg(sport, d, h, a, label, p=0.7, odds=1.5):
    return {"sport": sport, "d": d, "h": h, "a": a, "team": h, "label": label, "odds": odds, "letter": "B", "p": p, "k": 0}


def line(day, time, why, picks, total=None):
    t = total or 1.0
    for x in picks:
        t *= x["odds"]
    c = 1.0
    for x in picks:
        c *= x["p"]
    return json.dumps({"day": day, "time": time, "why": why, "total": t, "chance": c, "picks": picks})


def write(path, lines):
    open(path, "w").write("\n".join(lines) + "\n")


def match(conn, d, h, a, hg, ag):
    conn.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES (?,?,?,?,?,?,?)", (d, "X", "2026", h, a, hg, ag))


def test_sync_imports_every_set_once(conn, tmp_path):
    f = str(tmp_path / "s.jsonl")
    write(f, [line("2026-12-19", "10:00:00", "shuffle", [leg("football", "2026-12-19", "A", "B", "Home win")]),
              line("2026-12-19", "10:05:00", "settings", [leg("football", "2026-12-19", "C", "D", "Home win")])])
    assert shufflelog.sync(conn, f) == 2
    assert shufflelog.sync(conn, f) == 0                                # the same file again adds nothing
    write(f, [open(f).read().splitlines()[0], line("2026-12-19", "11:00:00", "shuffle", [leg("football", "2026-12-19", "E", "F", "Home win")])])
    assert shufflelog.sync(conn, f) == 1


def test_sync_survives_a_missing_or_broken_file(conn, tmp_path):
    assert shufflelog.sync(conn, str(tmp_path / "none.jsonl")) == 0
    write(str(tmp_path / "bad.jsonl"), ["not json", line("2026-12-19", "10:00:00", "shuffle", [leg("football", "2026-12-19", "A", "B", "Home win")])])
    assert shufflelog.sync(conn, str(tmp_path / "bad.jsonl")) == 1


def test_a_set_is_won_lost_or_waiting_from_the_final_scores(conn, tmp_path):
    f = str(tmp_path / "s.jsonl")
    write(f, [
        line("2026-12-19", "10:00:00", "shuffle", [leg("football", "2026-12-19", "A", "B", "Home win"), leg("basketball", "2026-12-19", "Celtics", "Heat", "Home win")]),   # won
        line("2026-12-19", "10:01:00", "shuffle", [leg("football", "2026-12-19", "C", "D", "Home win"), leg("football", "2026-12-19", "E", "F", "Home win")]),             # C lost, E waiting: already lost
        line("2026-12-19", "10:02:00", "shuffle", [leg("football", "2026-12-19", "E", "F", "Home win")]),                                                                   # waiting
    ])
    shufflelog.sync(conn, f)
    match(conn, "2026-12-19", "A", "B", 2, 0)
    match(conn, "2026-12-19", "C", "D", 0, 1)
    conn.execute("INSERT INTO bb_games (date, league, home, away, hp, ap) VALUES ('2026-12-19','NBA','Celtics','Heat',100,90)")
    out = {s["time"]: s["result"] for s in shufflelog.settle(conn)}
    assert out == {"10:00:00": "won", "10:01:00": "lost", "10:02:00": "waiting"}


def test_the_report_counts_shuffles_per_day_wins_and_the_money_if_each_set_was_played(conn, tmp_path):
    f = str(tmp_path / "s.jsonl")
    a, b = leg("football", "2026-12-19", "A", "B", "Home win", p=0.8, odds=2.0), leg("football", "2026-12-19", "C", "D", "Home win", p=0.6, odds=2.0)
    write(f, [line("2026-12-19", "10:00:00", "shuffle", [a]), line("2026-12-19", "10:01:00", "shuffle", [b]), line("2026-12-19", "10:02:00", "settings", [b]),
              line("2026-12-18", "09:00:00", "shuffle", [a])])
    shufflelog.sync(conn, f)
    match(conn, "2026-12-19", "A", "B", 1, 0)          # a wins
    match(conn, "2026-12-19", "C", "D", 0, 0)          # b loses
    r = shufflelog.report(conn)
    assert r["sets"] == 4 and r["settled"] == 4
    assert r["by_day"]["2026-12-19"] == 2 and r["by_day"]["2026-12-18"] == 1        # Shuffle-button presses per day
    allsets = r["all"]
    assert allsets["won"] == 2 and allsets["lost"] == 2 and allsets["n"] == 4
    assert allsets["units"] == pytest.approx(0.0)                                    # 2 wins at 2.00 (+1 each), 2 losses (-1 each)
    assert allsets["expected"] == pytest.approx(0.8 + 0.6 + 0.6 + 0.8)


def test_the_card_explains_whether_the_sets_win_and_is_honest_when_empty(conn, tmp_path):
    assert "No shuffled sets" in shufflelog.card(conn)
    f = str(tmp_path / "s.jsonl")
    write(f, [line("2026-12-19", "10:00:00", "shuffle", [leg("football", "2026-12-19", "A", "B", "Home win", p=0.8, odds=1.3)])])
    shufflelog.sync(conn, f)
    match(conn, "2026-12-19", "A", "B", 3, 0)
    html = shufflelog.card(conn)
    assert "Do the shuffled sets win?" in html and "1 of 1" in html

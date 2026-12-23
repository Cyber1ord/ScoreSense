import json

from scoresense import elo
from scoresense.db import connect, init_schema


def test_stronger_team_gets_higher_chance_and_chances_sum_to_one():
    h, d, a = elo.outcome_probs(1700, 1500)
    assert h > a and abs(h + d + a - 1) < 1e-9
    h2, d2, a2 = elo.outcome_probs(1500, 1500)
    assert h2 > a2                                  # home advantage
    assert elo.outcome_probs(1500, 1500, neutral=True)[0] == elo.outcome_probs(1500, 1500, neutral=True)[2]


def test_replay_moves_winner_up_and_is_zero_sum():
    r, log = elo.replay([("2025-01-01", "A", "B", 3, 0), ("2025-01-08", "A", "C", 1, 1)])
    assert r["A"] > 1500 > r["B"] and abs(sum(r.values()) - 3 * 1500) < 1e-9 and len(log) == 2


def test_name_matching_links_cup_spellings_to_league_names():
    n = elo.Names({"Man City", "Ath Bilbao", "Inter", "Paris SG"})
    assert n.canon("Manchester City") == "Man City" and n.canon("Athletic Club") == "Ath Bilbao"
    assert n.canon("Internazionale") == "Inter" and n.canon("Paris Saint-Germain") == "Paris SG"
    assert n.canon("Benfica") == "Benfica"           # not a league club: keeps its own name


def test_a_second_team_is_never_read_as_the_clubs_first_team():
    n = elo.Names({"Arsenal", "Celta Vigo", "Willem II", "Ajax", "Bayern Munich", "Bayern Munich II", "Stuttgart", "Leeds"})
    for name in ("Arsenal U21", "Celtic B", "VfB Stuttgart II", "Leeds United U21", "Jong Ajax", "Celta Vigo B", "Arsenal Women"):
        assert n.canon(name) == name                 # its results said something false about the first team, and the other way round
    assert n.canon("FC Bayern Munich II") == "Bayern Munich II" and n.canon("Willem II Tilburg") == "Willem II" and n.canon("Leeds United") == "Leeds"


def test_a_name_with_two_known_spellings_gives_the_same_answer_every_time():
    known = {"Alaves", "Alavés", "Malaga", "Málaga", "Cadiz", "Cádiz"}
    assert [elo.Names(known).canon(x) for x in ("Alaves CF", "Malaga CF", "Cadiz CF")] == ["Alaves", "Malaga", "Cadiz"]


def test_cups_load_and_make_a_line_for_a_cup_game(tmp_path):
    c = connect(str(tmp_path / "e.db")); init_schema(c)
    for i in range(30):
        c.execute("INSERT INTO matches(date,league,season,home,away,hg,ag) VALUES (?,?,?,?,?,?,?)",
                  (f"2025-0{1 + i % 9}-{10 + i % 10}", "E0", "s", "Man City" if i % 2 else "Arsenal", "Arsenal" if i % 2 else "Man City", 2, 0 if i % 3 else 2))
    ev = {"events": [{"date": "2025-11-05T20:00Z", "status": {"type": {"completed": True}}, "competitions": [{"competitors": [
        {"homeAway": "home", "score": "3", "team": {"displayName": "Manchester City"}}, {"homeAway": "away", "score": "0", "team": {"displayName": "Benfica"}}]}]}]}
    n, errs = elo.run_cups(c, lambda url, headers=None: json.dumps(ev), "2025-12-01", months=2)
    assert n == 1 and errs == []                    # same game seen in several requests is stored once
    ln = elo.line(c, "Manchester City", "Benfica", "2026-01-01")
    assert ln and ln["h"] > ln["a"]
    assert elo.line(c, "Manchester City", "Nobody FC", "2026-01-01") is None

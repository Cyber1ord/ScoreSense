from scoresense import names
from scoresense.db import connect, init_schema


def _db(tmp_path, played, fixtures):
    c = connect(str(tmp_path / "n.db")); init_schema(c)
    for i, (h, a) in enumerate(played):
        c.execute("INSERT INTO matches (date,league,season,home,away,hg,ag) VALUES (?,?,?,?,?,?,?)", (f"2025-01-{i + 1:02d}", "E0", "2425", h, a, 1, 0))
    for h, a in fixtures:
        c.execute("INSERT INTO fixtures (date,time,league,home,away) VALUES (?,?,?,?,?)", ("2026-12-13", "15:00", "E0", h, a))
    c.commit()
    return c


def test_clear_spelling_differences_are_settled_by_themselves_and_saved_as_name_fixes(tmp_path):
    c = _db(tmp_path, [("Rivera", "Valle"), ("Séville", "Lyon")], [("Rivera United FC", "Valle City"), ("Seville", "Lyon")])
    rv = names.review(c, "2026-12-13")
    auto = dict(rv["auto"])
    assert auto == {"Rivera United FC": "Rivera", "Valle City": "Valle", "Seville": "Séville"}
    assert c.execute("SELECT canonical FROM aliases WHERE alias='Rivera United FC'").fetchone()[0] == "Rivera"
    assert rv["guesses"] == [] and rv["nohistory"] == []


def test_a_team_that_only_ever_played_away_counts_as_known(tmp_path):
    c = _db(tmp_path, [("Alpha", "Awayonly")], [("Awayonly", "Alpha")])
    assert "Awayonly" in names.known_names(c)
    rv = names.review(c, "2026-12-13")
    assert rv == {"auto": [], "guesses": [], "nohistory": [], "hidden": 0}


def test_placeholders_are_hidden_and_unrelated_names_go_to_the_no_history_list(tmp_path):
    c = _db(tmp_path, [("Alpha", "Beta")], [("TBD Home", "TBD Away"), ("Gamma U21", "Delta II"), ("Zzyzx Rangers", "Alpha")])
    rv = names.review(c, "2026-12-13")
    assert rv["hidden"] == 4 and rv["nohistory"] == ["Zzyzx Rangers"] and rv["guesses"] == []


def test_a_close_but_unsure_name_is_offered_as_a_best_guess_not_saved(tmp_path):
    c = _db(tmp_path, [("Wolverhampton Wanderers", "Beta"), ("Brighton Hove Albion", "Beta")], [("Wolves", "Beta"), ("Brighton", "Beta")])
    rv = names.review(c, "2026-12-13")
    assert ("Brighton", "Brighton Hove Albion") in rv["auto"] + rv["guesses"]
    assert c.execute("SELECT COUNT(*) FROM aliases WHERE alias='Wolves'").fetchone()[0] == 0     # never saved without the person choosing

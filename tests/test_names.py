import pytest

from scoresense import names
from scoresense.db import connect, init_schema


def _db(tmp_path, played, fixtures):
    names._CACHE.clear()                                 # the app has one database; here every test has its own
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


def test_a_long_list_of_unknown_names_is_checked_quickly_so_the_settings_page_never_freezes(tmp_path):
    import time
    played = [(f"Team{i} Alpha", f"Team{i + 1} Beta") for i in range(1500)]
    c = _db(tmp_path, played, [(f"Zq{i} Unknownville", f"Yw{i} Nowhere") for i in range(200)])
    t = time.time()
    rv = names.review(c, "2026-12-13")
    assert time.time() - t < 3 and len(rv["nohistory"]) == 400
    t = time.time(); names.review(c, "2026-12-13"); assert time.time() - t < 0.2        # a second tap reuses the answer


@pytest.mark.parametrize("one, other, same", [
    ("Arsenal W", "Arsenal", False), ("Arsenal (W)", "Arsenal", False), ("Manchester City Women", "Manchester City", False), ("Barcelona Femeni", "Barcelona", False),
    ("Arsenal U21", "Arsenal", False), ("Arsenal U-21", "Arsenal", False), ("Celta B", "Celta Vigo", False), ("Bayern Munich II", "Bayern Munich", False),
    ("Celta B", "Celta Vigo B", True), ("Sociedad B", "Real Sociedad B", True), ("Willem II", "Willem II Tilburg", True), ("Juan Pablo II", "ADC Juan Pablo II College", True),
    ("Brighton", "Brighton & Hove Albion", True), ("Arsenal W", "Arsenal W FC", True), ("B. Dortmund", "Dortmund", True), ("Preston U20", "Preston U21", False),
    ("Jong Ajax", "Ajax", False), ("Jong AZ", "Jong AZ Alkmaar", True), ("Wolfsberger AC Amateure", "Wolfsberger AC", False)])
def test_a_womens_youth_or_second_side_is_never_taken_for_the_first_team(one, other, same):
    assert names.same_game(one, "Lyon", other, "Lyon") is same and names.same_game("Lyon", other, "Lyon", one) is same


def test_a_womens_or_second_team_is_not_suggested_as_its_clubs_first_team(tmp_path):
    c = _db(tmp_path, [("Espanyol", "Celta Vigo"), ("Lausanne", "Lausanne Sports II")], [("Espanyol W", "Celta De Vigo B"), ("Lausanne Sports", "Espanyol")])
    rv = names.review(c, "2026-12-13")
    assert rv["guesses"] == [("Lausanne Sports", "Lausanne")] and rv["nohistory"] == ["Celta De Vigo B", "Espanyol W"]


def test_opening_and_closing_slides_carry_the_new_name():
    from pathlib import Path
    for page in ("splash.html", "goodbye.html"):
        html = (Path(__file__).resolve().parent.parent / "android/app/src/main/assets" / page).read_text()
        assert "Proof<b>Pick</b>" in html and "Score<b>Sense</b>" not in html and "1X2" not in html


def test_a_club_that_the_cups_spell_differently_is_settled_to_its_leagues_name(tmp_path):
    """ESPN's cups write "West Bromwich Albion", the league's results "West Brom". A fix to the cup's name leaves the league's model without the club."""
    c = _db(tmp_path, [("West Brom", "Beta"), ("West Bromwich Albion", "Gamma")], [("West Bromwich", "Beta"), ("West Bromwich Albion FC", "Gamma")])
    c.execute("INSERT INTO espn_names (theirs, ours) VALUES ('West Bromwich Albion', 'West Brom'), ('Beta', 'Not Played Here')"); c.commit()
    rv = names.review(c, "2026-12-13")
    assert rv["guesses"] == [("West Bromwich", "West Brom")] and rv["auto"] == [("West Bromwich Albion FC", "West Brom")]
    assert c.execute("SELECT canonical FROM aliases WHERE alias='West Bromwich Albion FC'").fetchone()[0] == "West Brom"


def test_a_name_fix_also_counts_for_the_games_already_listed(tmp_path):
    from datetime import date, timedelta
    from scoresense.sources import add_alias
    c = _db(tmp_path, [("West Brom", "Beta")], [])
    soon, later, past = ((date.today() + timedelta(days=d)).isoformat() for d in (2, 9, -3))
    c.executemany("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", [
        (soon, "15:00", "E1", "Lincoln", "West Bromwich", 3.64, 3.4, 2.0), (soon, "15:00", "E1", "Lincoln", "West Brom", None, None, None),        # one real game, listed twice
        (later, "15:00", "E1", "West Bromwich", "Stoke", 1.9, 3.5, 4.1), (past, "15:00", "E1", "West Bromwich", "Derby", 1.8, 3.5, 4.4)]); c.commit()
    add_alias(c, "West Bromwich", "West Brom")
    assert [tuple(r) for r in c.execute("SELECT date, home, away, odds_h, odds_a FROM fixtures ORDER BY date")] == [
        (past, "West Bromwich", "Derby", 1.8, 4.4), (soon, "Lincoln", "West Brom", 3.64, 2.0), (later, "West Brom", "Stoke", 1.9, 4.1)]                # once, with its price; a played game stays as it was
    c.execute("INSERT INTO fixtures VALUES (?,'','E1','West Brom FC','Beta',NULL,NULL,NULL)", (later,)); c.commit(); names._CACHE.clear()
    assert names.review(c, date.today().isoformat())["auto"] == [("West Brom FC", "West Brom")]                                                       # settled by itself: the same
    assert c.execute("SELECT COUNT(*) FROM fixtures WHERE home='West Brom' AND away='Beta'").fetchone()[0] == 1

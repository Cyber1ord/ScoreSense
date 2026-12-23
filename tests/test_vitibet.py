import os
import sqlite3

from scoresense.db import connect, init_schema
from scoresense import vitibet

SAMPLE = open(os.path.join(os.path.dirname(__file__), "data", "vitibet_sample.html"), encoding="utf-8").read()


def test_parse_reads_picks_and_skips_games_without_a_tip():
    rows = vitibet.parse_tips(SAMPLE)
    names = {(r["home"], r["away"]) for r in rows}
    assert ("Anderlecht", "1899 Hoffenheim") in names
    assert ("MC Alger", "ES Setif") not in names          # no tip published
    assert ("Antofagasta", "San Luis") not in names       # already live: a tip now would not be a pre-match tip
    a = next(r for r in rows if r["home"] == "Anderlecht")
    assert (a["date"], a["time"]) == ("2026-12-10", "17:45")      # 18:45 on their Central European clock
    assert a["league"] == "World: UEFA Europa League"
    assert (a["p1"], a["px"], a["p2"]) == (0.41, 0.29, 0.30)
    assert a["idx"] == 0.51 and a["tip_score"] == "1-1" and a["tip"] == "1X"
    assert a["fid"] == "1636214"


def test_top_pick_uses_the_percentages_and_double_chance_is_kept_apart():
    a = next(r for r in vitibet.parse_tips(SAMPLE) if r["home"] == "Anderlecht")
    assert vitibet.top_pick(a) == "h"


def test_save_keeps_latest_pre_match_tip_and_grades_against_result(tmp_path):
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    rows = vitibet.parse_tips(SAMPLE)
    assert vitibet.save(c, rows) == len(rows)
    vitibet.save(c, rows)                                  # same page again: no duplicates
    assert c.execute("SELECT COUNT(*) FROM viti").fetchone()[0] == len(rows)
    c.execute("INSERT INTO matches (date,league,season,home,away,hg,ag) VALUES ('2026-12-10','X','2627','Anderlecht','1899 Hoffenheim',2,1)")
    g = vitibet.graded(c)
    one = next(x for x in g if x["home"] == "Anderlecht")
    assert one["result"] == "h" and one["pick_hit"] is True       # 41% home was its top chance
    assert one["tip_hit"] is True and one["score_hit"] is False   # "1X" covers a home win; the 1-1 score tip does not
    s = vitibet.summary(g)
    assert s["pick"][1] >= 1


def test_run_uses_only_the_allowed_pages(tmp_path):
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    seen = []
    rows, status, errs = vitibet.run_vitibet(c, lambda url, **k: seen.append(url) or SAMPLE)
    assert rows and not errs and "tips" in status
    assert all("clanek=quicktips" in u for u in seen)      # robots.txt allows this page


def test_lookup_allows_one_day_difference(tmp_path):
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    vitibet.save(c, vitibet.parse_tips(SAMPLE))
    assert vitibet.lookup(c, "2026-12-11", "Anderlecht", "1899 Hoffenheim")["p1"] == 0.41
    assert vitibet.lookup(c, "2026-12-13", "Anderlecht", "1899 Hoffenheim") is None


def test_compare_counts_only_games_where_app_and_vitibet_both_spoke(tmp_path):
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    vitibet.save(c, vitibet.parse_tips(SAMPLE))
    c.execute("INSERT INTO matches (date,league,season,home,away,hg,ag) VALUES ('2026-12-10','X','2627','Anderlecht','1899 Hoffenheim',0,2)")
    c.execute("INSERT INTO matches (date,league,season,home,away,hg,ag) VALUES ('2026-12-10','X','2627','Ararat-Armenia','NEC Nijmegen',0,2)")
    c.execute("INSERT INTO predictions VALUES ('t','2026-12-10','X','Anderlecht','1899 Hoffenheim',0.2,0.3,0.5,'dc-v2')")
    assert vitibet.compare(c) == {"n": 1, "app": 1, "viti": 0}   # app said away (right), Vitibet said home (wrong)


BASKET = open(os.path.join(os.path.dirname(__file__), "data", "vitibet_basket_sample.html"), encoding="utf-8").read()


def test_basket_parse_reads_tips_points_and_final_scores():
    rows = vitibet.parse_basket(BASKET)
    todo = [r for r in rows if r["final"] is None]
    done = [r for r in rows if r["final"] is not None]
    assert len(todo) == 2 and len(done) == 1                      # the live game is skipped
    f = todo[0]
    assert (f["home"], f["away"], f["league"]) == ("Fenerbahce", "Anadolu Efes", "EUROLEAGUE: Euroleague")
    assert (f["date"], f["time"]) == ("2026-12-10", "17:45")      # 18:45 on their Central European clock
    assert (f["p1"], f["px"], f["p2"]) == (0.82, 0.03, 0.15) and f["tip"] == "1" and f["pts"] == (94, 80)
    assert done[0]["final"] == (94, 49)


def test_basket_save_grades_only_tips_saved_before_the_game(tmp_path):
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    rows = vitibet.parse_basket(BASKET)
    todo = [r for r in rows if r["final"] is None]
    done = [r for r in rows if r["final"] is not None]
    vitibet.save_basket(c, done)                               # first seen already finished: not a pre-game tip
    assert c.execute("SELECT COUNT(*) FROM viti_bb").fetchone()[0] == 0
    vitibet.save_basket(c, todo)
    fake = dict(todo[0]); fake["final"] = (70, 90)             # the game ends 70-90: away win
    vitibet.save_basket(c, [fake])
    g = vitibet.graded_basket(c)
    one = next(x for x in g if x["home"] == "Fenerbahce")
    assert one["final"] == (70, 90) and one["result"] == "a" and one["pick_hit"] is False
    assert vitibet.summary_basket(g)["pick"] == (0, 1)


def test_refresh_saves_football_and_basketball_tips(tmp_path):
    from scoresense.loader import refresh
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    fake = lambda url, headers=None: BASKET if "basket" in url else SAMPLE
    rep = refresh(c, leagues=("E0",), sources=[{"name": "V", "kind": "vitibet", "url": "x"}], fetch=fake)
    assert not rep.errors and "basketball" in rep.status["V"]
    assert c.execute("SELECT COUNT(*) FROM viti").fetchone()[0] == 2
    assert c.execute("SELECT COUNT(*) FROM viti_bb").fetchone()[0] == 2


def test_lookup_matches_other_spellings_of_both_teams(tmp_path):
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    vitibet.save(c, vitibet.parse_tips(SAMPLE))               # Anderlecht v 1899 Hoffenheim
    assert vitibet.lookup(c, "2026-12-10", "Anderlecht", "TSG Hoffenheim")["p1"] == 0.41
    assert vitibet.lookup(c, "2026-12-10", "RSC Anderlecht", "Hoffenheim")["p1"] == 0.41
    assert vitibet.lookup(c, "2026-12-10", "Hoffenheim", "Anderlecht") is None          # home and away must agree
    assert vitibet.lookup(c, "2026-12-10", "Man United", "Hoffenheim") is None          # one side alone is not enough
    assert vitibet.lookup(c, "2026-12-10", "Anderlecht II", "Hoffenheim II") is None    # nor is the clubs' second teams' game


def test_games_only_vitibet_lists_become_fixtures_without_odds(tmp_path):
    c = connect(str(tmp_path / "t.db")); init_schema(c)
    rows = vitibet.parse_tips(SAMPLE)
    first = rows[0]
    c.execute("INSERT INTO fixtures (date,time,league,home,away,odds_h,odds_d,odds_a) VALUES (?,?,?,?,?,2.0,3.3,3.5)",
              (first["date"], first["time"], "B1", first["home"], first["away"]))   # a game another source already has
    added = vitibet.add_missing_fixtures(c, rows)
    assert added == len(rows) - 1 and vitibet.add_missing_fixtures(c, rows) == 0       # the second run adds nothing new
    got = c.execute("SELECT league, odds_h FROM fixtures WHERE home=? AND away=?", (rows[1]["home"], rows[1]["away"])).fetchone()
    assert got["league"].startswith("VB:") and got["odds_h"] is None
    assert c.execute("SELECT COUNT(*) FROM fixtures WHERE home=? AND away=?", (first["home"], first["away"])).fetchone()[0] == 1
    from scoresense.web import league_name, country_of
    assert league_name("VB:Poland: Ekstraklasa") == "Poland · Ekstraklasa" and country_of("VB:Poland: Ekstraklasa") == "Poland"

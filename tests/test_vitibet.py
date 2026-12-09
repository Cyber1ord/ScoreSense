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
    assert (a["date"], a["time"]) == ("2026-12-10", "18:45")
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

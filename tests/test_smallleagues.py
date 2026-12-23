"""Prices for the smaller leagues from football-data's free country files, joined to the games the app already lists."""
import datetime as dt

import pandas as pd
import pytest

from scoresense import smallleagues as sl
from scoresense.db import connect, init_schema

HEAD = "Country,League,Season,Date,Time,Home,Away,HG,AG,Res,PSCH,PSCD,PSCA,MaxCH,MaxCD,MaxCA,AvgCH,AvgCD,AvgCA,BFECH,BFECD,BFECA,B365CH,B365CD,B365CA,,,"
TODAY = "2026-12-20"


def line(day, home, away, hg, ag, avg=("2.00", "3.40", "3.80"), season="2026", time="18:00", res=None, b365=("1.95", "3.30", "3.70"), pin=("9.99", "9.99", "9.99"), country="Denmark"):
    d = dt.date.fromisoformat(day).strftime("%d/%m/%Y")
    res = res or ("H" if hg > ag else "A" if hg < ag else "D")
    return ",".join([country, "Superliga", season, d, time, home, away, str(hg), str(ag), res, *pin, "2.10", "3.60", "4.00", *avg, "2.05", "3.50", "3.90", *b365, "", "", ""])


def db(tmp_path):
    c = connect(str(tmp_path / "t.db"))
    init_schema(c)
    return c


CLUBS = [("AGF", "Aarhus"), ("Brøndby IF", "Brondby"), ("F.C. København", "FC Copenhagen"), ("Viborg FF", "Viborg")]
SCORES = [(2, 1), (0, 0), (3, 1), (1, 2), (0, 2), (4, 0), (1, 1), (2, 3), (3, 0), (0, 1), (5, 1), (2, 2)]


def season_games(start="2026-08-02"):
    """Twelve games between four clubs, one every four days: (day, our home, our away, their home, their away, score)."""
    out, d, k = [], dt.date.fromisoformat(start), 0
    for i in range(4):
        for j in range(4):
            if i != j:
                out.append((d.isoformat(), CLUBS[i][0], CLUBS[j][0], CLUBS[i][1], CLUBS[j][1], SCORES[k]))
                d, k = d + dt.timedelta(days=4), k + 1
    return out


def put_ours(c, games, shift=0, league="EX:den.1"):
    for day, h, a, _, _, (x, y) in games:
        d = (dt.date.fromisoformat(day) + dt.timedelta(days=shift)).isoformat()
        c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, yc_h) VALUES (?,?,?,?,?,?,?,1)", (d, league, "", h, a, x, y))
    c.commit()


def theirs(games, **kw):
    return "\n".join(line(day, h, a, x, y, **kw) for day, _, _, h, a, (x, y) in games)


class Site:
    """Stands in for football-data: remembers what was asked, and answers a Range the way the real site does."""

    def __init__(self, files=None, coming="", unchanged=()):
        self.files, self.coming, self.unchanged, self.asked = files or {}, coming, set(unchanged), []

    def __call__(self, url, headers=None):
        headers = headers or {}
        self.asked.append((url, headers))
        if url == sl.NEXT_URL:
            return self.coming
        code = url.rsplit("/", 1)[1][:-4]
        if code in self.unchanged and "If-Modified-Since" in headers:
            return ""                          # 304: nothing new
        body = HEAD + "\n" + self.files.get(code, "")
        n = int(headers["Range"].split("-")[1])
        return body if len(body) <= n else body[-n:]

    def codes(self):
        return [u.rsplit("/", 1)[1][:-4] for u, _ in self.asked if u != sl.NEXT_URL]


# ---- reading a file ----

def test_a_file_cut_at_the_front_is_read_without_its_header():
    text = (HEAD + "\n" + theirs(season_games()))[-900:]
    rows, bad = sl.parse(text)
    assert len(rows) >= 5 and bad == 0
    r = rows[-1]
    assert (r["home"], r["away"], r["hg"], r["ag"], r["season"]) == ("Viborg", "FC Copenhagen", 2, 2, "2026")
    assert r["odds"] == (2.0, 3.4, 3.8) and r["src"] == "AvgC" and r["date"] == "2026-09-15"


def test_pinnacle_is_never_used_and_bet365_fills_a_missing_average():
    rows, _ = sl.parse(HEAD + "\n" + line("2026-12-01", "A", "B", 1, 0, avg=("", "", "")) + "\n" + line("2026-12-02", "C", "D", 1, 0, avg=("", "", ""), b365=("", "", "")))
    assert rows[0]["odds"] == (1.95, 3.3, 3.7) and rows[0]["src"] == "B365C"
    assert rows[1]["odds"] is None                       # Pinnacle's 9.99 is there, but its prices have been out of date in these files since July 2025


def test_lines_that_do_not_add_up_are_counted_and_dropped():
    good = line("2026-12-01", "A", "B", 1, 0)
    rows, bad = sl.parse("\n".join([HEAD, good, line("2026-12-02", "C", "D", 1, 0, res="A"), "garbage,,,", line("2026-12-03", "E", "F", 2, 2)]))
    assert [r["home"] for r in rows] == ["A", "E"] and bad == 2


# ---- which club is which ----

def test_clubs_are_paired_by_the_games_both_sources_list():
    g = season_games()
    ours = [(day, h, a, *s) for day, h, a, _, _, s in g]
    rows, _ = sl.parse(HEAD + "\n" + theirs(g))
    assert sl.pair(ours, rows) == {"Aarhus": "AGF", "Brondby": "Brøndby IF", "FC Copenhagen": "F.C. København", "Viborg": "Viborg FF"}


def test_pairing_allows_for_a_day_either_way_and_leaves_an_unclear_club_alone():
    g = season_games()
    ours = [((dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat(), h, a, *s) for day, h, a, _, _, s in g]
    rows, _ = sl.parse(HEAD + "\n" + theirs(g) + "\n" + line("2026-10-05", "Vejle", "Aarhus", 1, 0))
    got = sl.pair(ours, rows)
    assert got["Aarhus"] == "AGF" and "Vejle" not in got


# ---- joining them ----

def test_games_the_app_has_get_the_closing_price_and_no_double_appears(tmp_path):
    c, g = db(tmp_path), season_games()
    put_ours(c, g, shift=1)                             # an evening game can carry the next day's date on the phone
    c.execute("UPDATE matches SET odds_h=1.5, odds_d=4, odds_a=7, odds_src='saved:espn' WHERE home='AGF' AND away='Viborg FF'")
    n, status, errs = sl.run(c, Site({"DNK": theirs(g)}), TODAY)
    assert not errs
    rows = c.execute("SELECT * FROM matches WHERE league='EX:den.1' ORDER BY date").fetchall()
    assert len(rows) == 12 and all((r["odds_h"], r["odds_src"], r["season"]) == (2.0, "AvgC", "2026") for r in rows)       # the average beats one saved price
    assert {r["home"] for r in rows} == {"AGF", "Brøndby IF", "F.C. København", "Viborg FF"} and rows[0]["yc_h"] == 1
    assert "12" in status


def test_older_games_are_added_under_the_names_the_app_uses(tmp_path):
    c, g = db(tmp_path), season_games()
    put_ours(c, g)
    old = [("2026-05-02", "", "", "Aarhus", "Brondby", (1, 0)), ("2026-05-03", "", "", "Horsens", "FC Copenhagen", (0, 3)), ("2024-01-02", "", "", "Aarhus", "Viborg", (1, 1))]
    sl.run(c, Site({"DNK": theirs(old, season="2025/2026") + "\n" + theirs(g)}), TODAY)
    got = [tuple(r) for r in c.execute("SELECT date, season, home, away, odds_src FROM matches WHERE date<'2026-08-01' ORDER BY date")]
    assert got == [("2026-05-02", "2025/2026", "AGF", "Brøndby IF", "AvgC"), ("2026-05-03", "2025/2026", "Horsens", "F.C. København", "AvgC")]       # 2024 is too old to keep


def test_a_game_that_cannot_be_paired_is_left_out_not_added_twice(tmp_path):
    c, g = db(tmp_path), season_games()
    put_ours(c, g)
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES ('2026-10-04','EX:den.1','','Vejle Boldklub','Esbjerg fB',1,0)")
    new = line("2026-10-04", "Vejle", "Esbjerg", 1, 0)
    n, status, errs = sl.run(c, Site({"DNK": theirs(g) + "\n" + new}), TODAY)
    assert c.execute("SELECT COUNT(*) FROM matches WHERE date='2026-10-04'").fetchone()[0] == 1 and "1 not matched" in status


def test_one_known_club_is_enough_to_recognise_the_other(tmp_path):
    """A newly promoted club has only a game or two in common: the club it played settles it, because nobody plays twice in three days."""
    c, g = db(tmp_path), season_games()
    put_ours(c, g)
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES ('2026-10-04','EX:den.1','','Odense Boldklub','AGF',1,0)")
    sl.run(c, Site({"DNK": theirs(g) + "\n" + line("2026-10-04", "Odense", "Aarhus", 1, 0)}), TODAY)
    r = c.execute("SELECT * FROM matches WHERE date='2026-10-04'").fetchall()
    assert len(r) == 1 and r[0]["home"] == "Odense Boldklub" and r[0]["odds_h"] == 2.0


def test_a_club_that_comes_up_later_takes_its_old_games_with_it(tmp_path):
    c, g = db(tmp_path), season_games()
    put_ours(c, g)
    old = line("2026-05-03", "Odense", "FC Copenhagen", 0, 3, season="2025/2026")
    sl.run(c, Site({"DNK": old + "\n" + theirs(g)}), TODAY)
    assert c.execute("SELECT home FROM matches WHERE date='2026-05-03'").fetchone()[0] == "Odense"
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES ('2026-12-19','EX:den.1','','Odense Boldklub','AGF',1,0)")
    sl.run(c, Site({"DNK": old + "\n" + theirs(g) + "\n" + line("2026-12-19", "Odense", "Aarhus", 1, 0)}), "2026-12-22")
    assert c.execute("SELECT home FROM matches WHERE date='2026-05-03'").fetchone()[0] == "Odense Boldklub"


def test_a_league_espn_has_not_answered_for_yet_waits(tmp_path):
    c = db(tmp_path)
    n, status, errs = sl.run(c, Site({"DNK": theirs(season_games())}), TODAY)
    assert n == 0 and not errs and c.execute("SELECT COUNT(*) FROM matches").fetchone()[0] == 0


def test_a_league_espn_does_not_carry_comes_in_whole_with_its_coming_games(tmp_path):
    c = db(tmp_path)
    c.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES ('2026-12-21','17:00','VB:Switzerland: Super League','FC Luzern','FC Sion')")
    c.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES ('2026-12-21','17:00','VB:Switzerland: Challenge League','FC Aarau','FC Wil')")
    coming = ("Country,League,Date,Time,Home,Away,PSH,PSD,PSA,MaxH,MaxD,MaxA,AvgH,AvgD,AvgA,BFEH,BFED,BFEA,B365H,B365D,B365A\n"
              "Switzerland,Super League,21/12/2026,15:30,Luzern,Sion,,,,2.20,3.60,3.50,2.10,3.45,3.30,2.18,3.6,3.45,2.1,3.4,3.3\n"
              "Russia,Premier League,21/12/2026,15:30,Zenit,Spartak,,,,2.20,3.60,3.50,2.10,3.45,3.30,,,,,,\n")
    past = [("2026-12-06", "", "", "Luzern", "Thun", (2, 0)), ("2026-12-07", "", "", "Sion", "Basel", (1, 1))]
    n, status, errs = sl.run(c, Site({"SWZ": theirs(past, season="2026/2027", country="Switzerland")}, coming), TODAY)
    assert not errs and n == 2
    assert [tuple(r) for r in c.execute("SELECT league, home, away, odds_h FROM matches ORDER BY date")] == [("EX:sui.1", "Luzern", "Thun", 2.0), ("EX:sui.1", "Sion", "Basel", 2.0)]
    fx = [tuple(r) for r in c.execute("SELECT date, time, league, home, away, odds_h, odds_d, odds_a FROM fixtures ORDER BY league")]
    assert fx == [("2026-12-21", "15:30", "EX:sui.1", "Luzern", "Sion", 2.10, 3.45, 3.30),
                  ("2026-12-21", "17:00", "VB:Switzerland: Challenge League", "FC Aarau", "FC Wil", None, None, None)]          # the same game under Vitibet's names is gone
    assert c.execute("SELECT best_h FROM fixture_best WHERE home='Luzern'").fetchone()[0] == 2.20
    assert c.execute("SELECT src FROM fixture_odds_src WHERE home='Luzern'").fetchone()[0] == "football-data"


def test_coming_prices_go_onto_the_game_espn_already_lists(tmp_path):
    c, g = db(tmp_path), season_games()
    put_ours(c, g)
    c.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES ('2026-12-22','00:00','EX:den.1','AGF','F.C. København')")
    coming = ("Country,League,Date,Time,Home,Away,PSH,PSD,PSA,MaxH,MaxD,MaxA,AvgH,AvgD,AvgA,BFEH,BFED,BFEA,B365H,B365D,B365A\n"
              "Denmark,Superliga,21/12/2026,23:00,Aarhus,FC Copenhagen,,,,2.20,3.60,3.50,2.10,3.45,3.30,,,,,,\n")
    sl.run(c, Site({"DNK": theirs(g)}, coming), TODAY)
    fx = c.execute("SELECT * FROM fixtures").fetchall()
    assert len(fx) == 1 and (fx[0]["date"], fx[0]["home"], fx[0]["odds_h"]) == ("2026-12-22", "AGF", 2.10)


# ---- what is downloaded ----

def test_only_the_end_of_a_file_is_read_and_nothing_when_it_has_not_changed(tmp_path):
    c, g = db(tmp_path), season_games()
    put_ours(c, g)
    site = Site({"DNK": theirs(g)})
    sl.run(c, site, TODAY)
    assert all(h["Range"] == f"bytes=-{sl.FULL}" and "If-Modified-Since" not in h for u, h in site.asked if u != sl.NEXT_URL)
    assert sorted(site.codes()) == sorted(sl.FILES)
    again = Site({"DNK": theirs(g)}, unchanged=sl.FILES)
    n, status, errs = sl.run(c, again, TODAY)
    dnk = next(h for u, h in again.asked if u.endswith("DNK.csv"))
    assert dnk["Range"] == f"bytes=-{sl.TAIL}" and dnk["If-Modified-Since"].endswith("GMT") and n == 0 and not errs


def test_the_whole_window_is_read_again_when_the_end_does_not_reach_back_far_enough(tmp_path, monkeypatch):
    c, g = db(tmp_path), season_games()
    put_ours(c, g)
    sl.run(c, Site({"DNK": theirs(g[:4])}), TODAY)
    monkeypatch.setattr(sl, "TAIL", 300)                 # two games: the last one stored is not among them
    site = Site({"DNK": theirs(g)})
    sl.run(c, site, TODAY)
    assert [h["Range"] for u, h in site.asked if u.endswith("DNK.csv")] == ["bytes=-300", f"bytes=-{sl.FULL}"]
    assert c.execute("SELECT COUNT(*) FROM matches WHERE odds_h IS NOT NULL").fetchone()[0] == 12


def test_one_failed_file_does_not_stop_the_others(tmp_path):
    c, g = db(tmp_path), season_games()
    put_ours(c, g)
    site = Site({"DNK": theirs(g)})

    def fetch(url, headers=None):
        if url.endswith("ARG.csv"):
            raise OSError("timed out")
        return site(url, headers)
    n, status, errs = sl.run(c, fetch, TODAY)
    assert len(errs) == 1 and "ARG" in errs[0] and c.execute("SELECT COUNT(*) FROM matches WHERE odds_h IS NOT NULL").fetchone()[0] == 12


def test_a_changed_layout_saves_nothing(tmp_path):
    c, g = db(tmp_path), season_games()
    put_ours(c, g)
    broken = "\n".join(line(day, h, a, x, y, res="X") for day, _, _, h, a, (x, y) in g)
    n, status, errs = sl.run(c, Site({"DNK": broken}), TODAY)
    assert any("layout" in e for e in errs) and c.execute("SELECT COUNT(*) FROM matches WHERE odds_h IS NOT NULL").fetchone()[0] == 0


# ---- what it is for ----

def test_the_model_reads_past_prices_in_a_smaller_league_once_they_are_in(tmp_path):
    from scoresense import trained
    from scoresense.form import Form, PRICES
    c = db(tmp_path)
    games, d = [], dt.date(2026, 3, 1)
    clubs = [f"Club {x}" for x in "ABCDEFGH"]
    for k in range(4):
        for i in range(8):
            for j in range(8):
                if i != j and (i + j + k) % 4 == 0:
                    games.append((d.isoformat(), clubs[i], clubs[j], clubs[i], clubs[j], (2, 0) if i < j else (0, 1)))
                    d += dt.timedelta(days=4)
    put_ours(c, games, league="EX:swe.1")

    def strong():
        full = pd.read_sql_query("SELECT * FROM matches WHERE league='EX:swe.1'", c, parse_dates=["date"])
        h, _ = Form(full).rows(pd.Timestamp(d), "Club A", "Club H", 0.3, 0.1)
        return trained.weights(h), [h[i] for i in PRICES]
    before, blank = strong()
    sl.run(c, Site({"SWE": theirs(games, avg=("1.40", "4.60", "7.50"))}), d.isoformat())
    after, prices = strong()
    assert before is not after and all(pd.isna(x) for x in blank) and not any(pd.isna(x) for x in prices)


# ---- in the refresh ----

def test_refresh_runs_it_after_espn(tmp_path, monkeypatch):
    from scoresense import loader, sources
    c = db(tmp_path)
    src = next(s for s in sources.load_sources(c) if s["kind"] == "small_csv")
    assert src["enabled"] and src["builtin"] and loader.KIND_ORDER["small_csv"] > loader.KIND_ORDER["espnleagues"] and "small_csv" in loader.FOOTBALL_KINDS
    seen = []
    monkeypatch.setattr(sl, "run", lambda conn, fetch, today: (seen.append(today), (7, "ok", []))[1])
    rep = loader.refresh(c, sources=[src], fetch=lambda *a, **k: "")
    assert seen and rep.rows_added == 7 and rep.status[src["name"]] == "ok"


def test_the_five_new_leagues_have_names_and_espn_is_not_asked_for_them():
    from scoresense import divisions, espnleagues as el
    for slug in sl.WHOLE:
        assert " · " in el.league_label("EX:" + slug) and divisions.tier("EX:" + slug) == 1
    asked = []

    def fetch(url, headers=None):
        asked.append(url)
        return '{"events": []}'
    import sqlite3
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    init_schema(c)
    el.run_espn_leagues(c, fetch, TODAY, months_back=0)
    assert asked and not any(f"/{slug}/" in u for u in asked for slug in sl.WHOLE) and any("/den.1/" in u for u in asked)


@pytest.mark.parametrize("code", sorted(sl.FILES) if hasattr(sl, "FILES") else [])
def test_every_file_belongs_to_a_league_the_app_can_name(code):
    from scoresense.espnleagues import LEAGUES
    assert sl.FILES[code] in LEAGUES


def test_the_tables_page_offers_these_leagues_with_the_current_season_only(tmp_path):
    from tests.test_web import get, seed, start
    path = str(tmp_path / "t.db")
    seed(path)
    c = connect(path)
    past = [("2025-05-04", "", "", "Luzern", "Thun", (0, 3)), ("2025-05-01", "", "", "Sion", "Thun", (0, 5))]
    sl.run(c, Site({"SWZ": theirs(past[::-1], season="2024/2025", country="Switzerland") + "\n" + theirs([("2025-05-10", "", "", "Luzern", "Sion", (2, 0))], season="2025/2026", country="Switzerland")}), "2025-05-15")
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES ('2025-05-11','EX:col.1','','Bogota','Cali',1,0)")
    c.commit()
    c.close()
    app, server, port = start(path)
    try:
        page = get(port, "/tables?league=EX:sui.1")[1]
        assert "Switzerland · Super League" in page and "Luzern" in page and "Sion" in page and "Thun" not in page
        assert "Colombia" not in page                       # no season labels there: its table would mix two seasons
    finally:
        server.shutdown()

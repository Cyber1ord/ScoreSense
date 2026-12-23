"""College and NBA: strengths read from the closing lines of earlier games."""
import gzip
import json

import numpy as np
import pandas as pd
import pytest

from scoresense import bball, bbline, bloader, shipped
from scoresense.db import connect, init_schema

DAY = pd.Timestamp("2026-11-05")


def league(days=30, teams=12, seed=3, edge=3.0, noise=11.0, fam="NBA"):
    """A made-up league: the closing line knows the true strengths, a score is the truth plus a lot of luck."""
    rng = np.random.default_rng(seed)
    names = [f"T{i}" for i in range(teams)]
    true = dict(zip(names, np.linspace(-9, 9, teams)))
    rows = []
    for d in range(days):
        order = rng.permutation(names)
        for h, a in zip(order[::2], order[1::2]):
            m = edge + true[h] - true[a]
            line, real, tot = round(2 * (m + rng.normal(0, 1))) / 2, m + rng.normal(0, noise), 225 + rng.normal(0, 15)
            rows.append(dict(date=DAY + pd.Timedelta(days=2 * d), home=h, away=a, hp=round((tot + real) / 2), ap=round((tot - real) / 2), neutral=0, spread=-line, total=225.0,
                             rest_h=2.0, rest_a=2.0))
    return pd.DataFrame(rows), true


def error(model, true, edge=3.0):
    return np.mean([abs(model.predict(h, a)["margin"] - (edge + true[h] - true[a])) for h in true for a in true if h != a])


def test_lines_teach_far_more_than_scores():
    g, true = league(days=12)
    end = g["date"].max() + pd.Timedelta(days=1)
    lines = bbline.LineModel("NBA").fit(g, end)
    scores = bball.BasketModel(*bball.FAMILY_PARAMS["NBA"]).fit(g, end)
    assert error(lines, true) < 1.5 < error(scores, true)


def test_the_line_of_the_day_itself_and_later_ones_are_never_read():
    g, _ = league(days=12)
    day = g["date"].unique()[8]
    twisted = g.copy()
    twisted.loc[twisted["date"] >= day, ["spread", "hp"]] = [40.0, 200]
    a, b = (bbline.LineModel("NBA").fit(x, pd.Timestamp(day)).predict("T3", "T8") for x in (g, twisted))
    assert a == b


def test_a_neutral_court_takes_the_home_edge_away_and_points_add_up():
    g, _ = league()
    m = bbline.LineModel("NCAA").fit(g, g["date"].max() + pd.Timedelta(days=1))
    home, away, neutral = m.predict("T3", "T8"), m.predict("T8", "T3"), m.predict("T3", "T8", neutral=True)
    assert neutral["margin"] == pytest.approx((home["margin"] - away["margin"]) / 2) and home["margin"] - neutral["margin"] == pytest.approx(3.0, abs=.7)
    assert home["pts_h"] + home["pts_a"] == pytest.approx(home["total"]) and home["pts_h"] - home["pts_a"] == pytest.approx(home["margin"])
    assert home["p_home"] + home["p_away"] == pytest.approx(1) and (home["p_home"] > .5) == (home["margin"] > 0) and home["unseen"] == []


def test_only_the_nba_pays_for_playing_two_days_in_a_row():
    g, _ = league()
    end = g["date"].max() + pd.Timedelta(days=1)
    nba, college = bbline.LineModel("NBA").fit(g, end), bbline.LineModel("NCAA").fit(g, end)
    assert nba.predict("T3", "T8", 1, 3)["margin"] == pytest.approx(nba.predict("T3", "T8", 3, 3)["margin"] - 2.1, abs=.6)
    assert college.predict("T3", "T8", 1, 3) == college.predict("T3", "T8", 3, 3)


def test_a_season_starts_from_the_end_of_the_last_one():
    g, _ = league(days=1, teams=4)
    start = {"m": {"T0": 10.0, "New York": 8.0, "Weak": -12.0}, "t": {"New York": 4.0}, "edge": 3.0, "base": 230.0, "low": -10.0}
    m = bbline.LineModel("NCAA").fit(g.iloc[:0], DAY, start)
    keep = bbline.FAMILIES["NCAA"]["carry"]
    p = m.predict("New York", "Weak")
    assert p["margin"] == pytest.approx(3.0 + keep * 20.0) and p["total"] == pytest.approx(230 + 4 * bbline.FAMILIES["NCAA"]["carry_total"]) and p["unseen"] == []
    q = m.predict("New York", "Nobody Heard Of")
    assert q["unseen"] == ["Nobody Heard Of"] and q["margin"] == pytest.approx(3.0 + keep * 8.0 + 10.0)


# ---- the store
def scoreboard(day="2026-12-26", state="pre", spread=3.5, total=214.5, ml=("+133", "-158"), neutral=False, home="New York Knicks", away="San Antonio Spurs", score=(0, 0)):
    odds = [{"spread": spread, "overUnder": total, "moneyline": {"home": {"close": {"odds": ml[0]}}, "away": {"close": {"odds": ml[1]}}}}] if spread is not None else []
    return {"events": [{"date": f"{day}T17:00Z", "name": "x", "status": {"type": {"state": state, "completed": state == "post"}},
                        "competitions": [{"neutralSite": neutral, "odds": odds, "competitors": [
                            {"homeAway": "home", "score": str(score[0]), "team": {"displayName": home}}, {"homeAway": "away", "score": str(score[1]), "team": {"displayName": away}}]}]}]}


@pytest.fixture
def c(tmp_path):
    conn = connect(str(tmp_path / "t.db"))
    init_schema(conn)
    return conn


def kept(c):
    return [tuple(r) for r in c.execute("SELECT date, home, neutral, spread, total, ROUND(odds_h,2), ROUND(odds_a,2) FROM bb_close ORDER BY date")]


def test_the_last_line_before_the_game_is_kept(c):
    bbline.keep(c, scoreboard(spread=3.5), "NBA", "2026-12-25")
    bbline.keep(c, scoreboard(spread=5.0, ml=("+170", "-205")), "NBA", "2026-12-26")
    assert kept(c) == [("2026-12-26", "New York Knicks", 0, 5.0, 214.5, 2.7, 1.49)]
    bbline.keep(c, scoreboard(state="in", spread=-11.0), "NBA", "2026-12-26")            # a price during the game says nothing about the teams
    bbline.keep(c, scoreboard(state="post", spread=None, score=(110, 99)), "NBA", "2026-12-27")
    assert kept(c)[0][3] == 5.0


def test_a_game_without_a_price_still_says_it_was_on_a_neutral_court(c):
    bbline.keep(c, scoreboard(state="post", spread=None, neutral=True, score=(70, 60)), "NCAA", "2026-12-27")
    assert kept(c) == [("2026-12-26", "New York Knicks", 1, None, None, None, None)]
    bbline.keep(c, scoreboard(spread=None, home="A", away="B"), "NCAA", "2026-12-25")     # nothing worth keeping yet
    assert len(kept(c)) == 1


def test_all_star_and_practice_games_are_left_out(c):
    star, practice = scoreboard(state="post", home="Team Stars", away="World", score=(47, 45)), scoreboard(state="post", score=(101, 99))
    star["events"][0]["competitions"][0]["type"] = {"abbreviation": "ALLSTAR"}
    practice["events"][0]["season"] = {"type": 1}
    assert bloader.parse_scoreboard(star, "NBA") == [] == bloader.parse_scoreboard(practice, "NBA") and len(bloader.parse_scoreboard(scoreboard(state="post", score=(101, 99)), "NBA")) == 1
    for d in (star, practice):
        d["events"][0]["status"]["type"] = {"state": "pre", "completed": False}
        assert bbline.keep(c, d, "NBA", "2026-12-25") == 0
    assert kept(c) == []


def fill(c, fam="NBA", days=30, teams=12):
    g, true = league(days=days, teams=teams, fam=fam)
    for r in g.itertuples():
        d = str(r.date.date())
        c.execute("INSERT OR IGNORE INTO bb_games VALUES (?,?,?,?,?,?)", (d, fam, r.home, r.away, r.hp, r.ap))
        c.execute("INSERT OR IGNORE INTO bb_close (date, league, home, away, neutral, spread, total) VALUES (?,?,?,?,0,?,?)", (d, fam, r.home, r.away, r.spread, r.total))
    c.commit()
    return g, true


def test_the_app_uses_it_for_college_and_nba_and_the_old_model_elsewhere(c):
    g, true = fill(c)
    for r in g.itertuples():
        c.execute("INSERT OR IGNORE INTO bb_games VALUES (?,?,?,?,?,?)", (str(r.date.date()), "EuroLeague", "E" + r.home, "E" + r.away, r.hp, r.ap))
    c.execute("INSERT INTO bb_odds (date, league, home, away, odds_h, odds_a) VALUES ('2027-01-05','NBA','T9','T2',1.2,4.5)")
    c.execute("INSERT INTO bb_odds (date, league, home, away, odds_h, odds_a) VALUES ('2027-01-05','EuroLeague','ET9','ET2',1.2,4.5)")
    c.commit()
    out = bball.predict_upcoming(c, "2027-01-04")
    a, b = out[("2027-01-05", "T9", "T2")], out[("2027-01-05", "ET9", "ET2")]
    assert a["family"] == "NBA" and a["margin"] == pytest.approx(3.0 + true["T9"] - true["T2"], abs=1.5) and a["sd_margin"] == bbline.FAMILIES["NBA"]["sd"]
    assert b["family"] == "EuroLeague" and b["sd_margin"] != a["sd_margin"]


def test_without_lines_the_old_model_still_works(c):
    fill(c)
    c.execute("DELETE FROM bb_close"); c.commit()
    c.execute("INSERT INTO bb_odds (date, league, home, away, odds_h, odds_a) VALUES ('2027-01-05','NBA','T9','T2',1.2,4.5)"); c.commit()
    assert bbline.build(c, "NBA", "2027-01-04") is None and ("2027-01-05", "T9", "T2") in bball.predict_upcoming(c, "2027-01-04")


def test_a_neutral_court_is_known_whichever_team_a_site_calls_home(c):
    fill(c, "NCAA")
    c.execute("INSERT INTO bb_close (date, league, home, away, neutral) VALUES ('2027-01-05','NCAA','T9','T2',1)")
    c.execute("INSERT INTO bb_odds (date, league, home, away, odds_h, odds_a) VALUES ('2027-01-06','NCAA','T2','T9',4.5,1.2)"); c.commit()      # a late game: one day later on his clock
    p = bball.predict_upcoming(c, "2027-01-04")[("2027-01-06", "T2", "T9")]
    m = bbline.build(c, "NCAA", "2027-01-04")
    assert p["margin"] == pytest.approx(m.predict("T2", "T9", neutral=True)["margin"])


def test_the_new_season_starts_from_the_lines_of_the_last_one(c):
    _, true = fill(c, days=60)                                                             # 360 games with a line: Nov 2026 to Mar 2027
    m = bbline.build(c, "NBA", "2027-10-25")
    assert m is not None and m.predict("T11", "T0")["margin"] == pytest.approx(3.0 + 18 * bbline.FAMILIES["NBA"]["carry"], abs=2.0)


# ---- the shipped history
@pytest.mark.shipped
def test_the_shipped_history_is_there_and_is_loaded_once(tmp_path):
    conn = connect(str(tmp_path / "t.db")); init_schema(conn)
    n = dict(conn.execute("SELECT league, COUNT(*) FROM bb_close WHERE spread IS NOT NULL GROUP BY league").fetchall())
    assert n["NCAA"] > 2000 and n["NBA"] > 400
    assert conn.execute("SELECT COUNT(*) FROM bb_games WHERE league='NCAA'").fetchone()[0] > 2500
    assert conn.execute("SELECT COUNT(*) FROM bb_close b LEFT JOIN bb_games g USING (date, home, away) WHERE g.hp IS NULL").fetchone()[0] == 0
    conn.execute("DELETE FROM bb_close"); conn.commit(); init_schema(conn)
    assert conn.execute("SELECT COUNT(*) FROM bb_close").fetchone()[0] == 0                # once per file, not at every start
    p = shipped.read(bbline.FILE)["start"]
    assert len(p["NCAA"]["m"]) > 340 and len(p["NBA"]["m"]) == 30 and 2 < p["NCAA"]["edge"] < 4 and p["NBA"]["season"] == 2025


def test_the_shipped_history_never_replaces_what_the_phone_saved(tmp_path, monkeypatch):
    conn = connect(str(tmp_path / "t.db")); init_schema(conn)
    conn.execute("INSERT INTO bb_close (date, league, home, away, neutral, spread) VALUES ('2026-12-01','NBA','A','B',0,-9.0)"); conn.commit()
    data = gzip.compress(json.dumps({"games": [["NBA", "2026-12-01", "A", "B", 100, 90, 0, -4.5, 220.5, 1.5, 2.6], ["NBA", "2026-12-02", "C", "D", 1, 2, 0, None, None, None, None]], "start": {}}).encode())
    monkeypatch.setattr(shipped, "raw", lambda name: data)
    assert bbline.load_shipped(conn) == 1 and bbline.load_shipped(conn) == 0
    assert [r[0] for r in conn.execute("SELECT spread FROM bb_close ORDER BY date")] == [-9.0, None] and conn.execute("SELECT COUNT(*) FROM bb_games").fetchone()[0] == 2


# ---- the loader
def test_the_nba_is_read_day_by_day_with_the_coming_lines(c):
    asked = []

    def fetch(url, headers=None):
        asked.append(url)
        if "nba/scoreboard" in url:
            day = url.split("dates=")[1][:8]; iso = f"{day[:4]}-{day[4:6]}-{day[6:]}"
            return json.dumps(scoreboard(iso, "post" if iso < "2026-12-24" else "pre", None if iso < "2026-12-24" else -2.5, score=(101, 99) if iso < "2026-12-24" else (0, 0)))
        return json.dumps({"events": []})
    for d in pd.date_range("2026-10-01", "2026-12-20"):
        c.execute("INSERT INTO bb_games VALUES (?,?,?,?,?,?)", (str(d.date()), "NBA", "A", "B", 100, 90))
    c.commit()
    rows, status, errs = bloader.run_bball(c, fetch, "2026-12-24", leagues=("NBA",))
    assert errs == [] and sorted(r["date"] for r in rows) == ["2026-12-21", "2026-12-22", "2026-12-23"]
    assert len(asked) == 5 and all("nba/scoreboard?dates=" in u for u in asked)             # three days of results, today and tomorrow; it used to be 60 requests
    assert [tuple(r) for r in c.execute("SELECT date, spread FROM bb_close WHERE spread IS NOT NULL ORDER BY date")] == [("2026-12-24", -2.5), ("2026-12-25", -2.5)]


def test_college_reads_this_season_only_and_the_coming_lines(c):
    asked = []

    def fetch(url, headers=None):
        asked.append(url)
        return json.dumps({"events": []})
    bloader.run_bball(c, fetch, "2026-11-05", leagues=("NCAA",))
    days = sorted(u.split("dates=")[1][:8] for u in asked)
    assert days == ["20261101", "20261102", "20261103", "20261104", "20261105", "20261106"]


# ---- the Model test
def test_the_model_test_scores_it_beside_the_closing_price(c):
    from scoresense import modeltest
    fill(c, days=60)
    c.execute("UPDATE bb_close SET odds_h=1/(1/(1+EXP(spread/6.5))), odds_a=1/(1-1/(1+EXP(spread/6.5)))"); c.commit()
    r = modeltest.basketball(c, 200, ["bball", "market"])
    by = {x["key"]: x for x in r["rows"]}
    assert by["bball"]["n"] == by["market"]["n"] > 190 and by["bball"]["ll"] < .69 and by["market"]["ll"] < .69      # a few made-up games end level


def test_a_row_scored_on_a_few_games_less_is_not_called_the_best():
    from scoresense import modeltest
    rows = [{"key": "bball", "label": "Basketball model", "n": 2000, "ll": .4552, "gap": .0061, "ci": .0061, "gap_n": 1653}, {"key": "market", "label": "Market price", "n": 1653, "ll": .4924}]
    text = " ".join(modeltest.verdict(rows))                                               # the 347 games without a price are mostly walkovers: they make any model look good
    assert "Lowest" not in text and "only 1,653 games" in text and "no clear difference from the market" in text

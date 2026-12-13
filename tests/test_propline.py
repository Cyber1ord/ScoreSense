import json

from scoresense import propline
from scoresense.db import connect, init_schema
from scoresense.loader import refresh
from scoresense.sources import get_setting, set_setting

KEY = "plk_secret_9876"


def game(home, away, when, books):
    """An Odds-API-style event. books: {key: (h, d, a, over25, under25)}."""
    bms = []
    for k, (h, d, a, o, u) in books.items():
        markets = [{"key": "h2h", "outcomes": [{"name": home, "price": h}, {"name": "Draw", "price": d}, {"name": away, "price": a}]}]
        if o:
            markets.append({"key": "totals", "outcomes": [{"name": "Over", "price": o, "point": 2.5}, {"name": "Under", "price": u, "point": 2.5},
                                                          {"name": "Over", "price": 1.3, "point": 1.5}]})
        bms.append({"key": k, "title": k.title(), "markets": markets})
    return {"id": "1", "sport_key": "soccer_epl", "home_team": home, "away_team": away, "commence_time": when, "bookmakers": bms}


FUTURE = "2099-01-10T15:00:00Z"
SAMPLE = json.dumps([
    game("Man City", "Tottenham", FUTURE, {"pinnacle": (1.50, 4.50, 6.50, 1.70, 2.20), "betmgm": (1.45, 4.40, 6.00, 1.75, 2.10)}),
    game("Arsenal", "Chelsea", "2001-01-01T12:00:00Z", {"betmgm": (2.0, 3.4, 3.8, None, None)}),          # already played: ignored
    game("Fulham", "Brentford", FUTURE, {"betmgm": (2.4, 3.3, 3.0, None, None)}),
])


def conn_with_key():
    c = connect(":memory:"); init_schema(c)
    set_setting(c, "propline_key", KEY); c.commit()
    return c


def test_parse_keeps_future_games_with_average_pinnacle_and_goal_prices():
    rows = propline.parse_events(SAMPLE)
    assert [(r["home"], r["away"]) for r in rows] == [("Man City", "Tottenham"), ("Fulham", "Brentford")]
    r = rows[0]
    assert abs(sum(r["all"]) - 1.0) < 1e-9 and r["all"][0] > 0.6                      # a heavy home favourite, margin removed
    assert r["pin"] is not None and r["pin"] != r["all"] and abs(sum(r["pin"]) - 1.0) < 1e-9
    assert r["ou"] == (1.725, 2.15)                                                    # only the 2.5 line, averaged over both books
    assert r["books"] == ["Betmgm", "Pinnacle"] and "totals" in r["markets"]
    assert rows[1]["pin"] is None and rows[1]["ou"] is None


def test_run_without_a_key_says_so_and_spends_nothing():
    c = connect(":memory:"); init_schema(c)
    rows, status, errs = propline.run(c, lambda u, headers=None: "[]", "2026-12-12")
    assert rows == [] and "no API key" in status and get_setting(c, "pl_calls_2026-12-12", "0") == "0"


def test_run_sends_the_key_in_a_header_not_the_address_and_counts_requests():
    c, seen = conn_with_key(), []

    def fetch(url, headers=None):
        seen.append((url, headers))
        return json.dumps([{"key": "soccer_epl"}, {"key": "basketball_nba"}]) if url.endswith("/sports") else SAMPLE
    rows, status, errs = propline.run(c, fetch, "2026-12-12")
    assert len(rows) == 2 and not errs and "2 upcoming games" in status and "1 with Pinnacle" in status
    assert all(KEY not in u and h["X-API-Key"] == KEY for u, h in seen)
    assert [u.split("/v1")[1].split("?")[0] for u, _ in seen] == ["/sports", "/sports/soccer_epl/odds"]      # only soccer competitions are asked for
    assert get_setting(c, "pl_calls_2026-12-12") == "2"


def test_run_falls_back_to_fewer_markets_when_the_free_key_refuses_the_richer_ones_and_stays_there():
    c, asked = conn_with_key(), []

    def fetch(url, headers=None):
        if url.endswith("/sports"):
            return json.dumps([{"key": "soccer_epl"}, {"key": "soccer_serie_a"}])
        asked.append(url.split("markets=")[1])
        if "both_teams_to_score" in asked[-1]:
            raise RuntimeError("403 Client Error: Forbidden")
        return SAMPLE
    rows, status, errs = propline.run(c, fetch, "2026-12-12")
    assert asked == ["h2h,totals,both_teams_to_score", "h2h,totals", "h2h,totals"]     # the second competition starts at the level that worked
    assert len(rows) == 4 and not errs and "markets asked: h2h,totals" in status


def test_run_stops_on_a_refused_key_without_leaking_it_and_respects_the_daily_cap():
    c = conn_with_key()

    def refused(url, headers=None):
        raise RuntimeError(f"401 Client Error: Unauthorized for {KEY}")
    rows, status, errs = propline.run(c, refused, "2026-12-12")
    assert rows == [] and "refused" in status and all(KEY not in e for e in errs)
    set_setting(c, "pl_calls_2026-12-13", str(propline.DAY_CAP)); c.commit()
    rows, status, errs = propline.run(c, lambda u, headers=None: SAMPLE, "2026-12-13")
    assert rows == [] and any("daily request limit" in e for e in errs)


def test_refresh_adds_lines_to_listed_games_and_only_fills_a_missing_goals_price():
    c = connect(":memory:"); init_schema(c)
    set_setting(c, "propline_key", KEY)
    c.execute("INSERT INTO fixtures VALUES ('2099-01-10','15:00','E0','Man City','Tottenham',1.5,4.5,6.5)")
    c.execute("INSERT INTO fixtures VALUES ('2099-01-10','17:30','E0','Fulham','Brentford',2.4,3.3,3.0)")
    c.execute("INSERT INTO fixture_ou VALUES ('2099-01-10','Fulham','Brentford',1.9,1.95)")        # football-data's own goals price
    c.commit()

    def fetch(url, headers=None):
        return json.dumps([{"key": "soccer_epl"}]) if url.endswith("/sports") else SAMPLE
    refresh(c, leagues=("E0",), seasons=("2526",), fetch=fetch, sources=[{"name": "p", "kind": "propline", "url": "https://x/v1"}])
    lines = {r["source"]: r for r in c.execute("SELECT * FROM ext_lines WHERE home='Man City'")}
    assert set(lines) == {"propline", "pinnacle"} and abs(lines["pinnacle"]["p_h"] + lines["pinnacle"]["p_d"] + lines["pinnacle"]["p_a"] - 1) < 1e-9
    assert c.execute("SELECT over_odds, under_odds FROM fixture_ou WHERE home='Man City'").fetchone()[:] == (1.725, 2.15)     # filled in
    assert c.execute("SELECT over_odds, under_odds FROM fixture_ou WHERE home='Fulham'").fetchone()[:] == (1.9, 1.95)          # not replaced
    assert c.execute("SELECT COUNT(*) FROM fixtures").fetchone()[0] == 2                                                       # nothing new to add: both games were listed


def test_probe_reports_books_markets_and_pinnacle_and_says_when_there_is_no_key():
    c = connect(":memory:"); init_schema(c)
    assert propline.probe(c, lambda u, headers=None: "[]").startswith("failed: no API key")
    set_setting(c, "propline_key", KEY); c.commit()

    def fetch(url, headers=None):
        return json.dumps([{"key": "soccer_epl"}, {"key": "soccer_serie_a"}]) if url.endswith("/sports") else SAMPLE
    out = propline.probe(c, fetch)
    assert out.startswith("OK") and "2 soccer competitions" in out and "Pinnacle: yes" in out and "Betmgm" in out and "totals" in out
    assert KEY not in propline.probe(c, lambda u, headers=None: (_ for _ in ()).throw(RuntimeError(f"500 error {KEY}")))


def test_refresh_adds_games_propline_lists_that_the_app_does_not_have_without_duplicating_respelt_ones():
    c = connect(":memory:"); init_schema(c)
    set_setting(c, "propline_key", KEY)
    c.execute("INSERT INTO fixtures VALUES ('2099-01-10','17:30','E0','Fulham FC','Brentford City',2.4,3.3,3.0)")      # the same game as PropLine's Fulham v Brentford, other spelling
    c.commit()
    events = {"soccer_epl": SAMPLE,
              "soccer_brazil_campeonato": json.dumps([game("Flamengo", "Santos", FUTURE, {"betmgm": (1.8, 3.5, 4.4, None, None), "pinnacle": (1.9, 3.5, 4.2, None, None)})])}

    def fetch(url, headers=None):
        if url.endswith("/sports"):
            return json.dumps([{"key": k} for k in events])
        return events[url.split("/sports/")[1].split("/")[0]]
    refresh(c, leagues=("E0",), seasons=("2526",), fetch=fetch, sources=[{"name": "p", "kind": "propline", "url": "https://x/v1"}])
    got = {(r["home"], r["away"]): r for r in c.execute("SELECT * FROM fixtures")}
    assert ("Man City", "Tottenham") in got and got[("Man City", "Tottenham")]["league"] == "E0"               # new game, league from the competition
    assert got[("Man City", "Tottenham")]["odds_h"] == 1.475 and got[("Man City", "Tottenham")]["odds_a"] == 6.25   # PropLine's own average price, nothing invented
    assert got[("Flamengo", "Santos")]["league"] == "OA:Brazil Campeonato" and got[("Flamengo", "Santos")]["odds_h"] == 1.85   # odds only, average of two books
    assert ("Fulham", "Brentford") not in got and len([k for k in got if "Fulham" in k[0]]) == 1                # not added twice
    assert c.execute("SELECT COUNT(*) FROM ext_lines WHERE home='Flamengo' AND source='pinnacle'").fetchone()[0] == 1


def test_league_for_maps_known_competitions_and_names_the_rest():
    assert propline.league_for("soccer_epl") == "E0" and propline.league_for("soccer_la_liga") == "SP1"
    assert propline.league_for("soccer_uefa_champs_league") == "OA:UEFA Champions League"
    assert propline.league_for("soccer_japan_j_league") == "OA:Japan J League"

import json

from scoresense import sources
from scoresense.db import connect, init_schema
from scoresense.loader import RESULTS_URL, FIXTURES_URL, refresh
from scoresense.sources import add_source, load_sources, probe, delete_source, set_enabled, add_alias

OPEN = json.dumps({"name": "Premier League", "matches": [
    {"round": "Matchday 1", "date": "2099-01-10", "time": "15:00", "team1": "Manchester City FC", "team2": "Arsenal FC"},
    {"round": "Matchday 1", "date": "2020-01-01", "team1": "Arsenal FC", "team2": "Manchester City FC", "score": {"ft": [1, 0]}},
    {"round": "Matchday 2", "date": "2099-01-17", "team1": "Brand New FC", "team2": "Arsenal FC"}]})


def conn():
    c = connect(":memory:")
    init_schema(c)
    return c


def test_builtin_sources_are_seeded_once():
    c = conn()
    init_schema(c)
    names = [s["name"] for s in load_sources(c)]
    assert len(names) == len(sources.BUILTIN) and all(s["builtin"] for s in load_sources(c))
    assert {s["kind"] for s in load_sources(c)} == {"results_csv", "fixtures_csv", "openfootball", "oddsapi", "vitibet", "basketball", "cups", "fpl", "espnleagues", "small_csv", "sporty", "sofascore", "propline", "apifootball", "gdelt"}


def test_add_toggle_delete_custom_source_but_never_delete_builtin():
    c = conn()
    sid = add_source(c, "My list", "fixtures_csv", "https://example.com/f.csv")
    assert [s["name"] for s in load_sources(c) if not s["builtin"]] == ["My list"]
    set_enabled(c, sid, False)
    assert not [s for s in load_sources(c) if s["id"] == sid][0]["enabled"]
    delete_source(c, sid)
    builtin = load_sources(c)[0]["id"]
    delete_source(c, builtin)
    assert len(load_sources(c)) == len(sources.BUILTIN)


def test_add_source_rejects_bad_kind_and_url():
    c = conn()
    for bad in [("x", "weird", "https://a.b/c"), ("x", "fixtures_csv", "ftp://a.b/c"), ("", "fixtures_csv", "https://a.b/c")]:
        try:
            add_source(c, *bad)
            assert False, bad
        except ValueError:
            pass


def test_openfootball_source_adds_unscored_games_and_maps_known_names():
    c = conn()
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES ('2025-01-01','E0','2425','Man City','Arsenal',1,0,NULL,NULL,NULL,NULL)")
    add_alias(c, "Manchester City FC", "Man City")
    add_alias(c, "Arsenal FC", "Arsenal")
    srcs = [s for s in load_sources(c) if s["kind"] == "openfootball"]
    rep = refresh(c, leagues=("E0",), seasons=("2526",), fetch=lambda url: OPEN, sources=srcs)
    rows = c.execute("SELECT date,home,away,odds_h FROM fixtures ORDER BY date").fetchall()
    assert [(r["home"], r["away"]) for r in rows] == [("Man City", "Arsenal"), ("Brand New FC", "Arsenal")]   # scored game skipped
    assert rows[0]["odds_h"] is None and "Brand New FC" in rep.unknown_names
    assert "2 upcoming" in rep.status[srcs[0]["name"]]


SPAIN = json.dumps({"matches": [
    {"date": "2099-01-03", "team1": "RCD Espanyol de Barcelona", "team2": "FC Barcelona"}, {"date": "2099-01-10", "team1": "RCD Espanyol de Barcelona", "team2": "Real Betis Balompié"},
    {"date": "2099-01-10", "team1": "CA Osasuna", "team2": "FC Barcelona"}, {"date": "2099-01-17", "team1": "FC Barcelona", "team2": "Elche CF"}]})


def _spain(text, listed=()):
    c = conn()
    c.executemany("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES ('2025-01-01','SP1','2425',?,?,1,0)", [("Barcelona", "Espanol"), ("Betis", "Osasuna"), ("Elche", "Barcelona")])
    c.executemany("INSERT INTO fixtures (date, league, home, away, odds_h) VALUES (?,?,?,?,?)", listed); c.commit()
    refresh(c, leagues=("SP1",), seasons=("2526",), fetch=lambda url: text, sources=[s for s in load_sources(c) if s["kind"] == "openfootball"])
    return [tuple(r) for r in c.execute("SELECT date, league, home, away FROM fixtures ORDER BY date, league, home")]


REAL = [("2099-01-03", "SP1", "Espanol", "Barcelona"), ("2099-01-10", "SP1", "Espanol", "Betis"), ("2099-01-10", "SP1", "Osasuna", "Barcelona"), ("2099-01-17", "SP1", "Barcelona", "Elche")]


def test_espanyol_is_not_read_as_barcelona():
    assert _spain(SPAIN) == REAL


def test_a_long_name_with_two_clubs_in_it_is_never_guessed():
    """Not on the name list in this spelling, but the list does know an Espanyol: then the Barcelona inside the name proves nothing."""
    assert _spain(SPAIN.replace("RCD Espanyol de Barcelona", "Reial Espanyol de Barcelona"))[0] == ("2099-01-03", "SP1", "Reial Espanyol de Barcelona", "Barcelona")


def test_games_once_listed_under_the_wrong_club_go_when_the_season_list_is_read_again():
    wrong = [("2099-01-03", "SP1", "Barcelona", "Barcelona", None), ("2099-01-10", "SP1", "Barcelona", "Betis", None)]
    stay = [("2099-01-10", "SP2", "Betis", "Cadiz", None), ("2099-01-17", "SP1", "Elche", "Betis", 2.5), ("2099-01-24", "SP1", "Barcelona", "Betis", None)]     # another league, a price, a day the list is silent on
    assert _spain(SPAIN, wrong + stay) == sorted(REAL + [s[:4] for s in stay], key=lambda r: r[:3])


def test_status_is_saved_on_the_source_row():
    c = conn()
    srcs = [s for s in load_sources(c) if s["kind"] == "openfootball"]
    refresh(c, leagues=("E0",), seasons=("2526",), fetch=lambda url: OPEN, sources=srcs)
    saved = [s for s in load_sources(c) if s["id"] == srcs[0]["id"]][0]
    assert "upcoming" in saved["last_status"] and saved["last_run"]


def test_failed_source_reports_error_and_does_not_stop_others():
    c = conn()

    def fetch(url):
        if "raw.githubusercontent" in url:
            raise OSError("no internet")
        return "Div,Date,Time,HomeTeam,AwayTeam\nE0,10/01/2099,15:00,A,B\n"
    rep = refresh(c, leagues=("E0",), seasons=("2526",), fetch=fetch,
                  sources=[s for s in load_sources(c) if s["kind"] != "results_csv"])
    assert any("no internet" in e for e in rep.errors)
    assert c.execute("SELECT COUNT(*) FROM fixtures").fetchone()[0] == 1


def test_probe_reports_rows_dates_and_upcoming_without_saving():
    c = conn()
    src = [s for s in load_sources(c) if s["kind"] == "openfootball"][0]
    text = probe(src, leagues=("E0",), fetch=lambda url: OPEN)
    assert "2 matches" in text and "2 upcoming" in text and "2099-01-17" in text
    assert c.execute("SELECT COUNT(*) FROM fixtures").fetchone()[0] == 0
    assert "failed" in probe(src, ("E0",), fetch=lambda url: (_ for _ in ()).throw(OSError("offline")))


def test_probe_knows_vitibet_and_basketball_sources():
    import json
    from scoresense.sources import probe
    from tests.test_vitibet import SAMPLE, BASKET
    assert probe({"kind": "vitibet", "url": "u"}, fetch=lambda u, headers=None: SAMPLE).startswith("OK: 2")
    espn = {"sports": [{"leagues": [{"teams": [{"team": {"id": "1"}}]}]}]}
    assert probe({"kind": "basketball", "url": "u"}, fetch=lambda u, headers=None: json.dumps(espn)).startswith("OK")
    assert "failed" not in probe({"kind": "vitibet", "url": "u"}, fetch=lambda u, headers=None: BASKET)


def test_basketball_odds_parse_and_save(tmp_path):
    import json
    from datetime import datetime, timedelta, timezone
    from scoresense import oddsapi
    from scoresense.db import connect, init_schema
    soon = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ev = [{"commence_time": soon, "home_team": "Boston Celtics", "away_team": "Miami Heat", "bookmakers": [
        {"markets": [{"key": "h2h", "outcomes": [{"name": "Boston Celtics", "price": 1.4}, {"name": "Miami Heat", "price": 3.0}]}]},
        {"markets": [{"key": "h2h", "outcomes": [{"name": "Boston Celtics", "price": 1.6}, {"name": "Miami Heat", "price": 2.8}]}]}]}]
    got = oddsapi.parse_bb_events(json.dumps(ev), "NBA")
    assert got[0]["odds_h"] == 1.5 and got[0]["odds_a"] == 2.9
    c = connect(str(tmp_path / "b.db")); init_schema(c)
    c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES ('oddsapi_key','K')"); c.commit()
    urls = []
    def fetch(url, headers=None):
        urls.append(url)
        if "euroleague" in url:
            raise RuntimeError("HTTP Error 404")
        return json.dumps(ev if "sports/basketball_nba/" in url else [])
    n, errs = oddsapi.run_oddsapi_basketball(c, fetch, "2026-12-10")
    assert n == 1 and errs == [] and len(urls) == 4
    assert c.execute("SELECT odds_h FROM bb_odds").fetchone()[0] == 1.5
    assert "K" not in " ".join(errs)


def test_best_price_and_bookmaker_are_kept(tmp_path):
    import json
    from datetime import datetime, timedelta, timezone
    from scoresense import oddsapi
    soon = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ev = [{"commence_time": soon, "home_team": "Arsenal", "away_team": "Chelsea", "bookmakers": [
        {"title": "Alpha", "markets": [{"key": "h2h", "outcomes": [{"name": "Arsenal", "price": 2.0}, {"name": "Draw", "price": 3.4}, {"name": "Chelsea", "price": 3.8}]}]},
        {"title": "Beta", "markets": [{"key": "h2h", "outcomes": [{"name": "Arsenal", "price": 2.2}, {"name": "Draw", "price": 3.2}, {"name": "Chelsea", "price": 4.0}]}]}]}]
    g = oddsapi.parse_events(json.dumps(ev), "E0")[0]
    assert (g["best_h"], g["best_d"], g["best_a"]) == (2.2, 3.4, 4.0) and g["best_bk"] == "Beta|Alpha|Beta" and g["odds_h"] == 2.1

from datetime import date
from pathlib import Path

from scoresense.db import connect, init_schema
from scoresense.loader import (
    canonical, default_seasons, parse_fixtures_csv, parse_results_csv, refresh,
)

DATA = Path(__file__).parent / "data"
RESULTS = (DATA / "E0_sample.csv").read_text()
FIXTURES = (DATA / "fixtures_sample.csv").read_text()


def fake_fetch(url: str) -> str:
    return FIXTURES if url.endswith("fixtures.csv") else RESULTS


def fresh_conn():
    conn = connect(":memory:")
    init_schema(conn)
    return conn


def test_parse_results_skips_blank_and_unscored_rows():
    rows = parse_results_csv(RESULTS, "E0", "2526")
    assert len(rows) == 29  # 30 data rows - 1 postponed (no score); blank line ignored
    assert sum(r["odds_h"] is None for r in rows) == 2  # rows with no CLOSING odds are kept (one has only opening odds)
    assert rows[0]["date"][:4] == "2025" and "-" in rows[0]["date"]  # ISO date


def test_parse_results_prefers_PSC_then_AvgC_then_B365_odds():
    rows = parse_results_csv(RESULTS, "E0", "2526")
    srcs = [r["odds_src"] for r in rows]
    assert srcs.count("PSC") == 26
    assert srcs.count("AvgC") == 1
    assert srcs.count("B365") == 0   # opening Bet365 odds are no longer passed off as closing odds
    assert [r["op_src"] for r in rows].count("B365") >= 1   # they are kept as opening odds instead
    assert srcs.count(None) == 2


def test_parse_fixtures_reads_teams_and_prefers_ps_odds():
    rows = parse_fixtures_csv(FIXTURES)
    assert [r["home"] for r in rows] == ["Arsenal", "Man City", "Promoted FC"]
    assert rows[0]["odds_h"] == 1.95  # PS odds win over B365
    assert rows[1]["odds_h"] == 1.8   # PS blank, falls back to B365


def test_canonical_uses_alias_table():
    conn = fresh_conn()
    conn.execute("INSERT INTO aliases VALUES ('Man Utd', 'Man United')")
    assert canonical(conn, "Man Utd") == "Man United"
    assert canonical(conn, "Arsenal") == "Arsenal"


def test_default_seasons_last_five():
    assert default_seasons(date(2026, 12, 6)) == ("2223", "2324", "2425", "2526", "2627")
    assert default_seasons(date(2026, 3, 1))[-1] == "2526"  # spring belongs to the season that began last summer


def test_refresh_reports_unknown_fixture_team():
    conn = fresh_conn()
    report = refresh(conn, leagues=("E0",), seasons=("2526",), fetch=fake_fetch)
    assert report.unknown_names == ["Promoted FC"]
    assert report.rows_added > 0
    assert conn.execute("SELECT COUNT(*) FROM fixtures").fetchone()[0] == 3  # not dropped


def test_refresh_applies_alias_before_matching_names():
    conn = fresh_conn()
    conn.execute("INSERT INTO aliases VALUES ('Promoted FC', 'Tottenham')")
    report = refresh(conn, leagues=("E0",), seasons=("2526",), fetch=fake_fetch)
    assert report.unknown_names == []


def test_refresh_is_idempotent():
    conn = fresh_conn()
    refresh(conn, leagues=("E0",), seasons=("2526",), fetch=fake_fetch)
    again = refresh(conn, leagues=("E0",), seasons=("2526",), fetch=fake_fetch)
    assert again.rows_added == 0


def test_refresh_collects_errors_without_raising():
    conn = fresh_conn()

    def flaky(url: str) -> str:
        if url.endswith("fixtures.csv"):
            raise RuntimeError("network down")
        return RESULTS

    report = refresh(conn, leagues=("E0",), seasons=("2526",), fetch=flaky)
    assert len(report.errors) == 1
    assert conn.execute("SELECT COUNT(*) FROM matches").fetchone()[0] == 29


def test_openfootball_file_that_is_a_list_does_not_crash():
    from scoresense.loader import parse_openfootball
    assert parse_openfootball("[]", "I1") == []
    assert parse_openfootball('[{"date":"2026-12-12","team1":"A","team2":"B"}]', "I1")[0]["home"] == "A"


def test_openfootball_score_given_as_a_list_counts_as_played():
    import json
    from scoresense.loader import parse_openfootball
    data = {"matches": [{"date": "2026-09-05", "team1": "A", "team2": "B", "score": [0, 0]},
                        {"date": "2026-09-06", "team1": "C", "team2": "D", "score": {"ft": [1, 0]}},
                        {"date": "2026-12-20", "team1": "E", "team2": "F"}]}
    out = parse_openfootball(json.dumps(data), "E0")
    assert [r["home"] for r in out] == ["E"]


def test_long_site_names_match_the_short_names_learned_from_results_in_the_same_refresh():
    """The first Refresh starts with an empty database: names must be matched against results saved moments earlier."""
    import json
    conn = fresh_conn()
    teams = sorted({r["home"] for r in parse_results_csv(RESULTS, "E0", "2526")})
    short = next(t for t in teams if t == "Man City") if "Man City" in teams else None
    assert short, teams
    of = {"matches": [{"date": "2099-01-10", "team1": "Manchester City FC", "team2": "Tottenham Hotspur FC"}]}

    def fetch(url, headers=None):
        return json.dumps(of) if "openfootball" in url or url.endswith(".json") else RESULTS
    rep = refresh(conn, leagues=("E0",), seasons=("2526",), fetch=fetch,
                  sources=[{"name": "o", "kind": "openfootball", "url": "https://x/openfootball/{season}/{code}.json"},
                           {"name": "r", "kind": "results_csv", "url": "https://x/{season}/{league}.csv"}])
    f = conn.execute("SELECT home, away FROM fixtures WHERE date='2099-01-10'").fetchone()
    assert f["home"] == "Man City" and f["away"] == "Tottenham"
    assert not rep.unknown_names


def test_cup_teams_without_history_are_not_reported_as_unmatched():
    import json
    conn = fresh_conn()
    rows = [{"date": "2099-01-10", "time": "18:45", "league": "OA:UEFA Europa League", "home": "Sturm Graz", "away": "Celje",
             "odds_h": 2.0, "odds_d": 3.0, "odds_a": 3.5}]
    from scoresense import loader
    loader_run = loader.refresh  # the Odds API source is simulated through its module function
    import scoresense.oddsapi as oa
    orig = oa.run_oddsapi
    oa.run_oddsapi = lambda conn_, fetch, today, url=None: (rows, "ok", [])
    try:
        rep = loader_run(conn, leagues=("E0",), seasons=("2526",), fetch=lambda u, headers=None: RESULTS,
                         sources=[{"name": "r", "kind": "results_csv", "url": "https://x/{season}/{league}.csv"},
                                  {"name": "a", "kind": "oddsapi", "url": "https://x"}])
    finally:
        oa.run_oddsapi = orig
    assert "Sturm Graz" not in rep.unknown_names and "Celje" not in rep.unknown_names


def test_parse_fixtures_reads_over_under_odds_and_refresh_keeps_them():
    text = ("Div,Date,Time,HomeTeam,AwayTeam,B365H,B365D,B365A,Avg>2.5,Avg<2.5,B365>2.5,B365<2.5\n"
            "E0,12/12/2026,15:00,Arsenal,Chelsea,1.9,3.6,4.2,1.70,2.10,1.75,2.05\n"
            "E0,12/12/2026,17:30,Man City,Liverpool,1.8,3.9,4.5,,,1.60,2.30\n"
            "E0,12/12/2026,20:00,Fulham,Brentford,2.4,3.3,3.0,,,,\n")
    rows = parse_fixtures_csv(text)
    assert (rows[0]["ou_over"], rows[0]["ou_under"]) == (1.70, 2.10)     # the average line comes first
    assert (rows[1]["ou_over"], rows[1]["ou_under"]) == (1.60, 2.30)     # falls back to Bet365
    assert rows[2]["ou_over"] is None
    conn = fresh_conn()
    refresh(conn, leagues=("E0",), seasons=("2627",), fetch=lambda url: text if url.endswith("fixtures.csv") else RESULTS)
    got = conn.execute("SELECT home, over_odds, under_odds FROM fixture_ou ORDER BY home").fetchall()
    assert [tuple(r) for r in got] == [("Arsenal", 1.70, 2.10), ("Man City", 1.60, 2.30)]
    assert conn.execute("SELECT COUNT(*) FROM fixtures").fetchone()[0] == 3     # the fixtures table itself is unchanged


def _recording_fetch(seen):
    def fetch(url, headers=None):
        seen.append(url)
        return FIXTURES if url.endswith("fixtures.csv") else RESULTS if "football-data" in url else "{}"
    return fetch


def _src(kind, url):
    return {"name": kind, "kind": kind, "url": url}


SRC_RESULTS = _src("results_csv", "https://www.football-data.co.uk/mmz4281/{season}/{league}.csv")
SRC_BASKET = _src("basketball", "https://site.api.espn.com/apis/site/v2/sports/basketball")


def test_scope_football_skips_basketball_and_scope_basketball_skips_football():
    seen = []
    refresh(fresh_conn(), leagues=("E0",), seasons=("2526",), fetch=_recording_fetch(seen), sources=[SRC_RESULTS, SRC_BASKET], scope="football")
    assert any("football-data" in u for u in seen) and not any("basketball" in u for u in seen)
    seen.clear()
    refresh(fresh_conn(), leagues=("E0",), seasons=("2526",), fetch=_recording_fetch(seen), sources=[SRC_RESULTS, SRC_BASKET], scope="basketball")
    assert any("basketball" in u for u in seen) and not any("football-data" in u for u in seen)


def test_quick_refresh_downloads_only_the_current_season_once_history_is_stored():
    seen = []
    conn = fresh_conn()
    refresh(conn, leagues=("E0",), fetch=_recording_fetch(seen), sources=[SRC_RESULTS])
    first = [u for u in seen if "football-data" in u]
    assert len(first) == 5                                            # an empty database needs the history (five seasons for a main league)
    for i in range(60):                                               # pretend an older season is already stored
        conn.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES (?,?,?,?,?,?,?)", (f"2024-0{1 + i % 9}-{10 + i // 9:02d}", "E0", "2425", f"H{i}", f"A{i}", 1, 0))
    conn.commit()
    seen.clear()
    refresh(conn, leagues=("E0",), fetch=_recording_fetch(seen), sources=[SRC_RESULTS])
    assert len([u for u in seen if "football-data" in u]) == 1
    seen.clear()
    refresh(conn, leagues=("E0",), fetch=_recording_fetch(seen), sources=[SRC_RESULTS], scope="full")
    assert len([u for u in seen if "football-data" in u]) == 5        # "full" re-downloads every season


def test_when_vitibet_cannot_be_reached_the_basketball_tips_are_not_tried_too():
    calls = []

    def down(url, headers=None):
        calls.append(url)
        raise OSError("connect timeout")
    refresh(fresh_conn(), leagues=("E0",), seasons=("2526",), fetch=down,
            sources=[_src("vitibet", "https://www.vitibet.com/")], scope="all")
    assert len(calls) == 1          # one 30-second wait is enough; the second would fail the same way


def test_vitibet_requests_give_up_after_eight_seconds(monkeypatch):
    from scoresense import loader
    seen = {}

    class R:
        content = b""
        def raise_for_status(self): pass
    monkeypatch.setattr(loader.requests, "get", lambda url, headers=None, timeout=None: seen.update(t=timeout) or R())
    loader._http_get("https://www.vitibet.com/index.php")
    assert seen["t"] == 8
    loader._http_get("https://example.com/x.csv")
    assert seen["t"] == 30


def test_no_write_lock_is_held_while_a_download_runs():
    """A slow download must never sit inside an open write transaction: saving a setting meanwhile would fail with 'database is locked'."""
    conn = fresh_conn()
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('pending', '1')")   # a write left open before the download
    held = []

    def fetch(url):
        held.append(conn.in_transaction)
        return fake_fetch(url)

    refresh(conn, leagues=("E0",), seasons=("2526",), fetch=fetch)
    refresh(conn, leagues=("E0",), seasons=("2526",), fetch=fetch)
    assert held and not any(held)


def test_the_highest_listed_price_is_kept_for_every_division():
    """football-data's fixture list carries the market's highest price (MaxH/D/A): the single pick and the Value page need it for the lower divisions, which no odds key covers."""
    text = ("Div,Date,Time,HomeTeam,AwayTeam,MaxH,MaxD,MaxA,AvgH,AvgD,AvgA\n"
            "E2,10/01/2099,15:00,Lincoln,Bolton,2.2,3.5,3.9,2.1,3.3,3.6\nE3,10/01/2099,15:00,Barrow,Crewe,,,,2.1,3.3,3.6\n")
    assert parse_fixtures_csv(text)[0]["best"] == {"h": (2.2, ""), "d": (3.5, ""), "a": (3.9, "")}
    assert parse_fixtures_csv(text)[1]["best"] is None
    c = fresh_conn()
    refresh(c, leagues=("E2", "E3"), seasons=("2627",), fetch=lambda url: text if url.endswith("fixtures.csv") else RESULTS)
    assert [tuple(r) for r in c.execute("SELECT home, best_h, best_a, best_bk FROM fixture_best")] == [("Lincoln", 2.2, 3.9, "||")]

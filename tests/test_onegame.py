"""One real game is one line in the list, whatever the feeds call it, and what hangs on it stays with it."""
import json
from datetime import date, timedelta

import pytest

from scoresense import espnleagues, extlines, names, track
from scoresense.db import connect, init_schema
from scoresense.loader import refresh
from scoresense.sources import add_alias, load_sources, set_setting

TODAY = date.today().isoformat()
day = lambda n: (date.today() + timedelta(days=n)).isoformat()
NIGHT, UCL, UEL = day(20), "EX:uefa.champions", "EX:uefa.europa"
# our leagues' own spelling, and what ESPN calls the same clubs
CLUBS = {"SP1": ["Ath Madrid", "Real Madrid", "Betis", "Villarreal", "Celta"], "F1": ["Paris SG", "Paris FC", "Rennes", "Lille"], "I1": ["Roma", "Como", "Inter", "Milan"], "G1": ["AEK", "Olympiakos"],
         "E0": ["Man City", "Man United", "Aston Villa", "Liverpool", "Arsenal", "Everton"], "D1": ["Dortmund", "Hoffenheim"], "T1": ["Fenerbahce", "Besiktas"], "B1": ["St. Gilloise", "Club Brugge"]}
ESPN = {"Atlético Madrid": "Ath Madrid", "Paris Saint-Germain": "Paris SG", "AS Roma": "Roma", "AEK Athens": "AEK", "Stade Rennais": "Rennes", "TSG Hoffenheim": "Hoffenheim", "Olympiacos": "Olympiakos",
        "Manchester City": "Man City", "Manchester United": "Man United", "Borussia Dortmund": "Dortmund", "Celta Vigo": "Celta", "Real Betis": "Betis", "Union St.-Gilloise": "St. Gilloise"}


@pytest.fixture
def c(tmp_path):
    c = connect(str(tmp_path / "t.db")); init_schema(c); extlines.ensure(c)
    c.executemany("INSERT OR IGNORE INTO matches (date, league, season, home, away, hg, ag) VALUES (?,?,'',?,?,1,0)",
                  [(day(-400 - i), lg, a, b) for lg, t in CLUBS.items() for i, (a, b) in enumerate(zip(t, t[1:] + t[:1]))])
    c.executemany("INSERT OR IGNORE INTO matches (date, league, season, home, away, hg, ag) VALUES (?,?,'',?,?,1,1)",
                  [(day(-40), UCL, "Bodo/Glimt", "Slavia Prague"), (day(-41), UEL, "Omonia Nicosia", "Hapoel Be'er"), (day(-42), UCL, "Slovan Bratislava", "Sabah FK")])
    c.executemany("INSERT OR REPLACE INTO espn_names (theirs, ours) VALUES (?,?)", ESPN.items()); c.commit()
    return c


def put(c, *rows):
    """rows: (league, home, away[, price[, day[, time]]])"""
    for r in rows:
        lg, h, a, odds, d, t = (*r, *((None, NIGHT, "21:00")[len(r) - 3:]))
        c.execute("INSERT INTO fixtures (date, time, league, home, away, odds_h, odds_d, odds_a) VALUES (?,?,?,?,?,?,?,?)", (d, t, lg, h, a, *(odds or (None,) * 3)))
    c.commit()


def games(c, what="league, home, away, odds_h"):
    return sorted(tuple(r) for r in c.execute(f"SELECT {what} FROM fixtures WHERE date>=?", (TODAY,)))


OA, OA2, OAE = "OA:UEFA Champions League", "OA:Uefa Champions League", "OA:UEFA Europa League"


def test_a_european_night_is_listed_once_whatever_the_feeds_call_it(c):
    put(c, (UCL, "Bodo/Glimt", "Atlético Madrid", (3.3, 3.8, 2.0)), (OA, "Bodo/Glimt", "Ath Madrid", (3.35, 3.82, 1.94)), (OA, "Bodø/Glimt", "Ath Madrid", (3.39, 3.88, 1.95)),
        (UCL, "AEK Athens", "AS Roma"), (OA, "AEK", "Roma", (3.95, 4.1, 1.73)),
        (UCL, "Como", "Paris Saint-Germain", (3.25, 3.7, 2.05)), (OA, "Como", "Paris SG", (3.16, 3.65, 2.06)), (OA2, "Como", "PSG", (3.12, 3.67, 2.09)),
        (UEL, "Besiktas", "Union St.-Gilloise", (2.1, 3.8, 3.0)), (OAE, "Besiktas", "St. Gilloise", (1.94, 3.47, 3.38)), (OAE, "Besiktas", "Union SG", (2.0, 3.55, 3.5)), (OAE, "Besiktas", "Union Saint-Gilloise", (1.88, 3.43, 3.64)),
        (UEL, "Stade Rennais", "Omonia Nicosia", (1.36, 5.25, 7.0)), (OAE, "Rennes", "Omonoia FC", (1.41, 4.46, 6.27)),
        (UEL, "Olympiacos", "TSG Hoffenheim", (2.15, 3.7, 3.0)), (OAE, "Olympiakos", "Hoffenheim", (2.29, 3.27, 2.84)),
        (UEL, "Hapoel Be'er", "Celta Vigo", (7.5, 5.0, 1.36)), (OAE, "Hapoel Be'er Sheva", "Celta", (5.0, 3.95, 1.56)))
    names.tidy_fixtures(c, TODAY)
    once = [(UCL, "AEK Athens", "AS Roma", 3.95), (UCL, "Bodo/Glimt", "Atlético Madrid", 3.3), (UCL, "Como", "Paris Saint-Germain", 3.25), (UEL, "Besiktas", "Union St.-Gilloise", 2.1),
            (UEL, "Hapoel Be'er", "Celta Vigo", 7.5), (UEL, "Olympiacos", "TSG Hoffenheim", 2.15), (UEL, "Stade Rennais", "Omonia Nicosia", 1.36)]
    assert games(c) == once                                    # ESPN's spelling, which the results come in; its price where it has one, the bookmakers' where it has none
    names.tidy_fixtures(c, TODAY)
    assert games(c) == once


def test_a_cup_game_only_the_bookmakers_list_joins_the_cup_so_my_model_knows_it(c):
    put(c, (OA, "Fenerbahce", "Villarreal", (2.25, 3.6, 2.85)), ("OA:Uefa Nations League", "Belgien", "Deutschland", (2.7, 3.5, 2.5)), ("OA:Greek Super League 2", "Panionios", "Kallithea", (2.0, 3.0, 3.5)))
    c.execute("INSERT INTO tracked (date, time, league, home, away, slip_pick) VALUES (?,'20:00',?,'Fenerbahce','Villarreal','h')", (NIGHT, OA)); c.commit()
    names.tidy_fixtures(c, TODAY)
    assert tuple(c.execute("SELECT league, time FROM tracked").fetchone()) == (UCL, "21:00")
    assert games(c) == [(UCL, "Fenerbahce", "Villarreal", 2.25), ("OA:Greek Super League 2", "Panionios", "Kallithea", 2.0), ("OA:Uefa Nations League", "Belgien", "Deutschland", 2.7)]      # sides nobody knows stay odds only


def test_two_clubs_of_one_city_are_never_taken_for_each_other(c):
    put(c, (UCL, "Real Madrid", "Manchester City"), (UCL, "Atlético Madrid", "Manchester United"), (OA, "Ath Madrid", "Man United", (1.8, 3.6, 4.4)), (OA, "Real Madrid", "Man City", (2.4, 3.5, 2.8)),
        ("OA:Cup", "Paris FC", "Everton", (2.2, 3.3, 3.3)), ("F1", "Paris SG", "Everton", (1.4, 4.8, 7.0)))
    names.tidy_fixtures(c, TODAY)
    assert games(c) == [(UCL, "Atlético Madrid", "Manchester United", 1.8), (UCL, "Real Madrid", "Manchester City", 2.4), ("F1", "Paris SG", "Everton", 1.4), ("OA:Cup", "Paris FC", "Everton", 2.2)]


def test_his_picks_and_the_price_lines_go_with_the_game(c):
    put(c, (UCL, "Lille", "Slovan Bratislava", (1.11, 8.5, 17.0)), (OA, "Lille", "ŠK Slovan Bratislava", (1.12, 8.46, 18.0)), (UCL, "Aston Villa", "Borussia Dortmund", (2.0, 3.7, 3.35)), (OA, "Aston Villa", "Dortmund", (1.97, 3.68, 3.38)))
    for lg, h, a in ((UCL, "Lille", "Slovan Bratislava"), (OA, "Lille", "ŠK Slovan Bratislava"), (OA, "Aston Villa", "Dortmund")):
        c.execute("INSERT INTO tracked (date, time, league, home, away, slip_pick, slip_src) VALUES (?,'21:00',?,?,?,'h','mine')", (NIGHT, lg, h, a))
    c.execute("INSERT INTO my_basket (date, league, home, away, label) VALUES (?,?,'Aston Villa','Dortmund','Home win')", (NIGHT, OA))
    c.execute("INSERT INTO ext_lines VALUES ('pinnacle',?,'Aston Villa','Dortmund',0.48,0.25,0.27,?)", (NIGHT, TODAY)); c.commit()
    names.tidy_fixtures(c, TODAY)
    assert sorted(tuple(r) for r in c.execute("SELECT home, away, slip_pick FROM tracked")) == [("Aston Villa", "Borussia Dortmund", "h"), ("Lille", "Slovan Bratislava", "h")]      # one real pick counts once
    assert [tuple(r) for r in c.execute("SELECT home, away, label FROM my_basket")] == [("Aston Villa", "Borussia Dortmund", "Home win")]
    assert [tuple(r) for r in c.execute("SELECT source, away, p_h FROM ext_lines")] == [("pinnacle", "Borussia Dortmund", 0.48)]
    c.execute("INSERT INTO matches (date, league, home, away, hg, ag) VALUES (?,?,'Aston Villa','Borussia Dortmund',2,1)", (NIGHT, UCL))
    assert {t["home"]: t["score"] for t in track.graded(c)}["Aston Villa"] == "2-1"                 # and it finds its result, which comes in ESPN's spelling


SEASON = json.dumps({"matches": [{"date": NIGHT, "time": "20:15", "team1": "Aston Villa FC", "team2": "Liverpool FC"}]})


def _refresh(c, kinds, answers):
    def fetch(url, headers=None):
        return next((v for k, v in answers.items() if k in url), "[]")
    return refresh(c, leagues=("E0",), seasons=("2526",), fetch=fetch, sources=[s for s in load_sources(c) if s["kind"] in kinds], scope="football")


def test_a_game_listed_the_wrong_way_round_is_turned_with_its_price_and_his_picks(c):
    put(c, ("E0", "Liverpool", "Aston Villa", (2.04, 3.57, 2.94)))
    c.execute("INSERT INTO tracked (date, time, league, home, away, app_pick, slip_pick, odds_h, odds_a) VALUES (?,'21:15','E0','Liverpool','Aston Villa','a','h',2.04,2.94)", (NIGHT,))
    c.execute("INSERT INTO my_basket (date, league, home, away, label) VALUES (?,'E0','Liverpool','Aston Villa','Home or draw')", (NIGHT,))
    c.execute("INSERT INTO ext_lines VALUES ('propline',?,'Liverpool','Aston Villa',0.45,0.25,0.30,?)", (NIGHT, TODAY)); c.commit()
    _refresh(c, ["openfootball"], {"en.1.json": SEASON})
    assert games(c, "home, away, odds_h, odds_d, odds_a") == [("Aston Villa", "Liverpool", 2.94, 3.57, 2.04)]
    assert [tuple(r) for r in c.execute("SELECT home, away, app_pick, slip_pick, odds_h, odds_a FROM tracked")] == [("Aston Villa", "Liverpool", "h", "a", 2.94, 2.04)]      # he picked Liverpool, and still does
    assert [tuple(r) for r in c.execute("SELECT home, label FROM my_basket")] == [("Aston Villa", "Draw or away")]
    assert [tuple(r) for r in c.execute("SELECT home, p_h, p_a FROM ext_lines")] == [("Aston Villa", 0.30, 0.45)]


def _event(home, away, prices, sport, when=None):
    books = [{"key": k, "title": k, "markets": [{"key": "h2h", "outcomes": [{"name": home, "price": h}, {"name": "Draw", "price": d}, {"name": away, "price": a}]}]} for k, (h, d, a) in prices.items()]
    return {"id": home, "sport_key": sport, "commence_time": when or f"{NIGHT}T19:00:00Z", "home_team": home, "away_team": away, "bookmakers": books}


@pytest.mark.parametrize("kind,setting,sport", [("oddsapi", "oddsapi_key", "soccer_uefa_champs_league"), ("propline", "propline_key", "soccer_uefa_champions_league")])
def test_a_bookmaker_feed_finds_the_game_already_listed(c, kind, setting, sport):
    put(c, (UCL, "AEK Athens", "AS Roma", (4.0, 4.1, 1.74), NIGHT, "20:00"), ("E0", "Aston Villa", "Liverpool", None, NIGHT, "20:00"))
    set_setting(c, setting, "K")
    three = lambda h, d, a: {"pinnacle": (h, d, a), "b2": (h, d, a), "b3": (h, d, a)}
    ucl, epl = json.dumps([_event("AEK Athens FC", "Roma", three(3.9, 4.0, 1.8), sport)]), json.dumps([_event("Liverpool", "Aston Villa", three(2.0, 3.5, 3.0), "soccer_epl")])       # and one the wrong way round
    for _ in range(2):
        _refresh(c, [kind], {"/sports/soccer_epl/": epl, f"/sports/{sport}/": ucl, "/sports": json.dumps([{"key": sport}, {"key": "soccer_epl"}])})
        assert games(c, "league, home, away") == [("E0", "Aston Villa", "Liverpool"), (UCL, "AEK Athens", "AS Roma")]
    lines = {r["home"]: (round(r["p_h"], 1), round(r["p_a"], 1)) for r in c.execute("SELECT * FROM ext_lines WHERE source=?", (kind,))}
    assert lines == {"Aston Villa": (0.3, 0.5), "AEK Athens": (0.2, 0.5)}                                                                                                            # each price on its own side
    assert tuple(c.execute("SELECT best_h, best_a FROM fixture_best WHERE home='Aston Villa'").fetchone()) == (3.0, 2.0)


def test_a_cup_tie_between_two_clubs_of_one_league_is_not_a_league_game(c):
    cup, league = day(19), day(5)
    put(c, ("E0", "Everton", "Man City", (3.1, 3.4, 2.2), cup, "21:00"), ("EX:eng.league_cup", "Everton", "Manchester City", None, cup, "21:00"),
        ("D1", "Dortmund", "Hoffenheim", (1.6, 4.2, 5.0), day(40), "20:45"))                             # the last: a tie whose cup has no list yet. Those two have had their league game there
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES (?,'D1','2627','Dortmund','Hoffenheim',2,2)", (day(-20),)); c.commit()
    _refresh(c, ["openfootball"], {"en.1.json": json.dumps({"matches": [{"date": league, "time": "20:15", "team1": "Everton FC", "team2": "Manchester City FC"}]})})
    assert games(c, "date, league, home, away, odds_h") == [(league, "E0", "Everton", "Man City", None), (cup, "EX:eng.league_cup", "Everton", "Manchester City", 3.1)]      # the league game used to vanish: "it has a price on another day"


def test_an_odds_feeds_cup_keeps_its_name_even_between_two_clubs_of_one_league(c):
    set_setting(c, "propline_key", "K")
    c.executemany("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES (?,'E0','2627',?,?,1,0)", [(day(-9 - n), h, a) for n in range(6) for h, a in (("Aston Villa", f"X{n}"), ("Arsenal", f"Y{n}"))]); c.commit()
    ask = lambda key: _refresh(c, ["propline"], {f"/sports/{key}/": json.dumps([_event("Aston Villa", "Arsenal", {"b1": (3.0, 3.4, 2.3)}, key)]), "/sports": json.dumps([{"key": key}])})
    ask("soccer_england_super_cup")
    assert games(c) == [("OA:England Super Cup", "Aston Villa", "Arsenal", 3.0)]
    c.execute("DELETE FROM fixtures"); c.commit()
    ask("soccer_england_top_division")                                                                   # a league by a name nobody told the app: there the shared league is right
    assert games(c) == [("E0", "Aston Villa", "Arsenal", 3.0)]


@pytest.mark.parametrize("listed", [True, False])
def test_a_club_of_another_continent_is_not_read_as_ours(c, listed):
    """Inter Miami is no Inter, and Liverpool of Montevideo no Liverpool."""
    set_setting(c, "propline_key", "K")
    if listed:
        put(c, ("EX:usa.1", "Inter Miami CF", "Atlanta United FC", None, NIGHT, "20:00"), ("EX:conmebol.libertadores", "Liverpool Montevideo", "Barcelona SC", None, NIGHT, "20:00"))
    mls, lib = json.dumps([_event("Inter Miami CF", "Atlanta United FC", {"b1": (1.5, 4.5, 6.0)}, "soccer_mls")]), json.dumps([_event("Liverpool Montevideo", "Barcelona SC", {"b1": (2.5, 3.2, 2.9)}, "soccer_copa_libertadores")])
    _refresh(c, ["propline"], {"/sports/soccer_mls/": mls, "/sports/soccer_copa_libertadores/": lib, "/sports": json.dumps([{"key": "soccer_mls"}, {"key": "soccer_copa_libertadores"}])})
    assert [g[1:] for g in games(c)] == [("Liverpool Montevideo", "Barcelona SC", 2.5), ("Inter Miami CF", "Atlanta United FC", 1.5)]


def test_a_price_only_one_odds_feed_has_goes_on_the_listed_game_and_stays_up_to_date(c):
    set_setting(c, "propline_key", "K")
    put(c, (UCL, "AEK Athens", "AS Roma", None, NIGHT, "20:00"), ("E0", "Arsenal", "Everton", None, NIGHT, "20:00"))
    def feed(p):
        rows = {"soccer_uefa_champions_league": [_event("AEK", "Roma", {"b1": p}, "x"), _event("Villarreal", "Como", {"b1": p}, "x")], "soccer_epl": [_event("Arsenal", "Everton", {"b1": p}, "x")]}
        _refresh(c, ["propline"], {**{f"/sports/{k}/": json.dumps(v) for k, v in rows.items()}, "/sports": json.dumps([{"key": k} for k in rows])})
        return {h: o for _, h, _, o in games(c)}
    assert feed((3.9, 4.0, 1.8)) == {"AEK Athens": 3.9, "Villarreal": 3.9, "Arsenal": None}             # football-data's leagues wait for football-data's price, as before
    assert feed((3.5, 4.0, 1.9)) == {"AEK Athens": 3.5, "Villarreal": 3.5, "Arsenal": None}
    line = [{"moneyline": {"home": {"close": {"odds": "+320"}}, "away": {"close": {"odds": "-125"}}, "draw": {"close": {"odds": "+300"}}}}]
    e = ev(NIGHT, "AEK Athens", "AS Roma", hour="19:00"); e["competitions"][0]["odds"] = line
    espn(c, "uefa.champions", e, ev(NIGHT, "Villarreal", "Como", hour="19:00"))
    assert {h: o for _, h, _, o in games(c)}["AEK Athens"] == 4.2
    assert feed((3.3, 4.0, 2.0)) == {"AEK Athens": 4.2, "Villarreal": 3.3, "Arsenal": None}             # ESPN has a price of its own now: that one counts


def test_a_name_fix_takes_his_picks_along(c):
    put(c, ("E1", "Lincoln", "West Bromwich", (3.64, 3.4, 2.0)))
    c.execute("INSERT INTO tracked (date, time, league, home, away, slip_pick) VALUES (?,'16:00','E1','Lincoln','West Bromwich','a')", (NIGHT,)); c.commit()
    add_alias(c, "West Bromwich", "West Brom")
    assert [tuple(r) for r in c.execute("SELECT home, away, slip_pick FROM tracked")] == [("Lincoln", "West Brom", "a")]


# ---- ESPN changes its list: the club gets its real name, "TBD" its opponent, television another day

def ev(d, home, away, state="STATUS_SCHEDULED", hour="15:00"):
    done = state == "STATUS_FULL_TIME"
    comp = {"competitors": [{"homeAway": "home", "team": {"displayName": home}, "score": "2"}, {"homeAway": "away", "team": {"displayName": away}, "score": "1"}]}
    return {"id": home + away, "date": f"{d}T{hour}Z", "status": {"type": {"completed": done, "name": state, "state": "in" if state == "STATUS_FIRST_HALF" else "post" if done else "pre"}}, "competitions": [comp]}


def espn(c, slug, *events, fail=(), many=0):
    """One reading of ESPN's lists of a competition: each event goes in the list of its own month."""
    def fetch(url, headers=None):
        month = url.split("dates=")[1][:6]
        if month in fail:
            raise OSError("no internet")
        return json.dumps({"events": [e for e in events if e["date"][:7].replace("-", "") == month] + [ev(TODAY, f"Filler {i}", f"Other {i}") for i in range(many) if month == TODAY[:7].replace("-", "")]})
    espnleagues.run_espn_leagues(c, fetch, TODAY, months_back=0, leagues=[slug])


def test_a_game_espn_renames_moves_or_calls_off_leaves_no_second_line_behind(c):
    a, b = day(3), day(4)
    put(c, ("EX:eng.fa", "Cambridge United", "TBD Away", None, a, "16:00"))                             # stored by an older version
    espn(c, "eng.fa", ev(a, "Leicester City", "Wigan Athletic"), ev(a, "LUTON TOWN", "Portsmouth"), ev(a, "Wrexham", "Watford"), ev(a, "Barnet", "York City"), ev(TODAY, "Crewe", "Notts County"))
    c.execute("INSERT INTO tracked (date, time, league, home, away, slip_pick) VALUES (?,'16:00','EX:eng.fa','Leicester City','Wigan Athletic','h')", (a,)); c.commit()
    espn(c, "eng.fa", ev(b, "Leicester City", "Wigan Athletic", hour="19:30"), ev(a, "Cambridge United", "Wycombe Wanderers"), ev(a, "Luton Town", "Portsmouth"), ev(a, "Wrexham", "Watford", "STATUS_POSTPONED"), ev(TODAY, "Crewe", "Notts County", "STATUS_FIRST_HALF"))
    assert games(c, "date, home, away") == sorted([(TODAY, "Crewe", "Notts County"), (a, "Cambridge United", "Wycombe Wanderers"), (a, "Luton Town", "Portsmouth"), (b, "Leicester City", "Wigan Athletic")])      # Barnet is off the list, Wrexham put off; Crewe is being played
    assert [tuple(r) for r in c.execute("SELECT date, home FROM tracked")] == [(b, "Leicester City")]      # his pick waits for the new day


def test_a_game_without_an_opponent_is_not_listed_and_a_new_kick_off_time_is(c):
    a = day(3)
    espn(c, "ksa.1", ev(a, "Al Nassr", "Al Hilal", hour="15:00"), ev(a, "TBD Home", "Al Wasl"))
    before = games(c, "time, home, away")
    espn(c, "ksa.1", ev(a, "Al Nassr", "Al Hilal", hour="17:00"), ev(a, "TBD Home", "Al Wasl"))
    after = games(c, "time, home, away")
    assert [g[1:] for g in before] == [g[1:] for g in after] == [("Al Nassr", "Al Hilal")]
    assert int(after[0][0][:2]) == (int(before[0][0][:2]) + 2) % 24                                       # the old hour would have hidden the game two hours too early


def test_nothing_goes_when_espns_list_is_empty_cut_short_or_did_not_arrive(c):
    a = day(2)
    listed = [(a, "ASA", "Guarany"), (a, "Goias", "Aparecidense")]
    first = [ev(a, h, x) for _, h, x in listed]
    espn(c, "club.friendly", *first)
    assert games(c, "date, home, away") == listed
    espn(c, "club.friendly")                                                                             # an empty answer
    espn(c, "club.friendly", first[0], fail=(a[:7].replace("-", ""),))                                   # no answer
    assert games(c, "date, home, away") == listed
    espn(c, "club.friendly", first[0], many=espnleagues.LIMIT)                                           # a list as long as ESPN sends goes on: the rest of the month is unknown
    assert set(listed) <= set(games(c, "date, home, away"))


def test_a_club_can_play_two_friendlies_on_one_day(c):
    a = day(2)
    espn(c, "club.friendly", ev(a, "Goias", "Aparecidense", hour="13:00"), ev(a, "Goias", "Gama", hour="17:00"))
    espn(c, "club.friendly", ev(a, "Goias", "Aparecidense", hour="13:00"), ev(a, "Goias", "Gama", hour="17:00"))
    assert len(games(c)) == 2


def test_a_game_already_played_never_swallows_a_coming_one(c):
    """Two clubs can meet twice at one ground (a season in two halves). When the coming game goes off ESPN's list, his pick must not land on the game of six weeks ago."""
    a = day(6)
    espn(c, "mex.1", ev(a, "Atlas", "Toluca"), ev(a, "Puebla", "Tijuana"))
    c.execute("INSERT INTO tracked (date, time, league, home, away, slip_pick) VALUES (?,'16:00','EX:mex.1','Atlas','Toluca','h')", (a,)); c.commit()
    old = ev(day(-40), "Atlas", "Toluca", "STATUS_FULL_TIME")
    def fetch(url, headers=None):
        month = url.split("dates=")[1][:6]
        return json.dumps({"events": [e for e in (old, ev(a, "Puebla", "Tijuana")) if e["date"][:7].replace("-", "") == month]})
    espnleagues.run_espn_leagues(c, fetch, TODAY, months_back=2, leagues=["mex.1"])
    assert [tuple(r) for r in c.execute("SELECT date, home FROM tracked")] == [(a, "Atlas")]
    assert [t["score"] for t in track.graded(c)] == [None]


def test_a_cup_tie_with_the_same_names_in_both_feeds_joins_the_cup(c):
    a = day(3)
    put(c, ("E0", "Arsenal", "Everton", (1.5, 4.2, 6.5), a, "15:00"))
    espn(c, "eng.fa", ev(a, "Arsenal", "Everton", hour="12:00"))
    assert games(c) == [("EX:eng.fa", "Arsenal", "Everton", 1.5)]


def test_a_called_off_game_goes_even_when_an_odds_feed_once_had_a_price(c):
    a, old = day(3), day(-12)
    espn(c, "eng.fa", ev(a, "Barnet", "York City"), ev(a, "Luton", "Portsmouth"), ev(a, "Crewe", "Notts County"))
    c.executemany("INSERT INTO ext_lines VALUES (?,?,?,?,0.5,0.25,0.25,?)", [("propline", a, "Barnet", "York City", old), ("vitibet", a, "Luton", "Portsmouth", TODAY)]); c.commit()
    espn(c, "eng.fa", ev(a, "Crewe", "Notts County"))
    assert games(c, "home") == [("Crewe",)]                                                              # one price is twelve days old, the other is no price
    c.execute("INSERT INTO ext_lines VALUES ('pinnacle',?,'Crewe','Notts County',0.5,0.25,0.25,?)", (a, TODAY)); c.commit()
    espn(c, "eng.fa", ev(a, "Wrexham", "Watford"))
    assert games(c, "home") == [("Crewe",), ("Wrexham",)]                                                # bookmakers take bets on it today: it is on


def test_football_datas_date_wins_over_an_older_one(c):
    a, b = day(3), day(4)
    put(c, ("E1", "Derby", "Stoke", (2.2, 3.3, 3.3), a, "16:00"))
    csv = "Div,Date,Time,HomeTeam,AwayTeam,AvgH,AvgD,AvgA\nE1," + "/".join(reversed(b.split("-"))) + ",12:30,Derby,Stoke,2.10,3.40,3.50\n"
    refresh(c, leagues=("E1",), seasons=("2627",), fetch=lambda url, headers=None: csv, sources=[s for s in load_sources(c) if s["kind"] == "fixtures_csv"], scope="football")
    assert games(c, "date, home, away, odds_h") == [(b, "Derby", "Stoke", 2.1)]


def test_football_datas_name_for_a_club_wins_over_one_the_app_does_not_know(c):
    """An odds feed had "Lincoln v West Bromwich" first. A club plays once a day in its league, so football-data's "Lincoln v West Brom" is that game."""
    a = day(2)
    put(c, ("E1", "Lincoln", "West Bromwich", (3.64, 3.4, 2.0), a, "16:00"), ("E1", "Stoke", "Derby", (2.0, 3.4, 3.6), a, "16:00"))
    c.executemany("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES (?,'E1','2627',?,?,1,0)", [(day(-9), "Lincoln", "Hull"), (day(-9), "West Brom", "Stoke"), (day(-16), "Derby", "Lincoln")]); c.commit()
    csv = "Div,Date,Time,HomeTeam,AwayTeam,AvgH,AvgD,AvgA\n" + "".join(f"E1,{'/'.join(reversed(a.split('-')))},15:00,{h},{x},3.50,3.40,2.05\n" for h, x in (("Lincoln", "West Brom"), ("Hull", "Derby")))
    refresh(c, leagues=("E1",), seasons=("2627",), fetch=lambda url, headers=None: csv, sources=[s for s in load_sources(c) if s["kind"] == "fixtures_csv"], scope="football")
    assert games(c, "home, away") == [("Hull", "Derby"), ("Lincoln", "West Brom"), ("Stoke", "Derby")]      # Stoke v Derby stays: two clubs the app knows apart are never taken for one

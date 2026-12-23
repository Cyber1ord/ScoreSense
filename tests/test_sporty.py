"""SportyBet prices that pay more than the fair price: reading the feed, choosing, saving, grading and showing them."""
import datetime as dt
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from scoresense import sporty
from scoresense.db import connect, init_schema
from scoresense.sources import get_setting, set_setting

NOW = dt.datetime(2026, 12, 26, 9, 0, tzinfo=dt.timezone.utc)
PIN = (1.50, 4.60, 7.20)                       # fair for the home side: 1.52


def game(eid="g1", league="epl", home="Arsenal", away="Fulham", start="2026-12-26T15:00:00Z", sporty_p=(1.62, 4.2, 6.0), pin=PIN, exch=None, status="scheduled", score=None, result=None):
    def book(key, px):
        outs = [{"name": n, "side": s, "price": f"{p:.3f}", "american": "+100"} for n, s, p in ((home, "home", px[0]), (away, "away", px[2]), ("Draw", "draw", px[1]))]
        return {"key": key, "name": key.title(), "markets": [{"key": "moneyline_3way", "period": "game", "line": None, "main": True, "paused": False, "updated_at": "2026-12-26T08:50:00Z", "outcomes": outs}]}
    books = [book(k, p) for k, p in (("sportybet_ng", sporty_p), ("pinnacle", pin), ("betfair_ex_uk", exch)) if p]
    return {"id": eid, "kind": "game", "sport": "soccer", "league": league, "start_time": start, "live": False, "status": status, "ended_at": None,
            "home": {"id": "h", "name": home}, "away": {"id": "a", "name": away}, "score": score, "result": result, "books": books}


class Feed:
    """Stands in for api.dino.markets: the same questions, the same shape of answers, and it adds up the checks each call would cost."""

    def __init__(self, events=(), leagues=None, books=("sportybet_ng", "sportybet_gh", "pinnacle", "betfair_ex_uk", "bet365"), fail=()):
        self.events, self.books, self.fail = list(events), books, set(fail)
        self.leagues = leagues or sorted({e["league"] for e in self.events} | {"empty_league"})
        self.cost, self.asked = 0, []

    def __call__(self, url, headers=None):
        assert headers["Authorization"] == "Bearer k" and "k" not in urlsplit(url).query.split("&")
        u = urlsplit(url)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        path = u.path.split("/v2/")[1]
        self.asked.append((path, q))
        if path == "books":
            return json.dumps({"books": [{"key": k, "name": k, "regions": ["africa"]} for k in self.books]})
        if path == "leagues":
            return json.dumps({"leagues": [{"league": k, "sport": "soccer", "name": k.upper().replace("_", " "), "kind": "game", "has_scores": True} for k in self.leagues] + [{"league": "nba", "sport": "basketball", "name": "NBA", "kind": "game"}]})
        if q.get("league") in self.fail:
            raise OSError("timed out")
        want = set(q["books"].split(","))
        out = []
        for e in self.events:
            if q.get("league") and e["league"] != q["league"]:
                continue
            if q.get("event_ids") and e["id"] not in q["event_ids"].split(","):
                continue
            if q.get("start_after") and e["start_time"] < q["start_after"] or q.get("start_before") and e["start_time"] > q["start_before"]:
                continue
            if "event_ids" not in q and e["status"] != "scheduled":
                continue
            b = [x for x in e["books"] if x["key"] in want]
            if b or "event_ids" in q:
                out.append({**e, "books": b})
        out = out[:int(q.get("limit", 25))]
        self.cost += sum(1 for e in out if e["books"])
        return json.dumps({"as_of": "2026-12-26T09:00:00Z", "events": out, "next_cursor": None})

    def odds(self):
        return [q for p, q in self.asked if p == "odds"]


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(sporty, "PAUSE", 0)
    conn = connect(str(tmp_path / "s.db"))
    init_schema(conn)
    set_setting(conn, "sporty_key", "k")
    sporty.ensure(conn)
    return conn


def picks(c):
    return [dict(r) for r in c.execute("SELECT * FROM sporty_picks ORDER BY start, home")]


# ---- the fair price ----

def test_the_fair_price_takes_the_bookmakers_cut_out():
    p = sporty.fair(PIN)
    assert abs(sum(p) - 1) < 1e-9 and 0.64 < p[0] < 0.66 and p[0] > (1 / 1.5) / sum(1 / x for x in PIN)      # favourites keep more than even scaling gives them
    assert sporty.fair((1.5, 4.6, None)) is None and sporty.fair((1.5, 1.0, 7.0)) is None


# ---- reading and choosing ----

def test_a_price_is_read_only_when_all_three_results_are_there():
    e = game()
    assert sporty.prices(e) == {"sportybet_ng": (1.62, 4.2, 6.0), "pinnacle": PIN}
    m = e["books"][0]["markets"][0]
    m["outcomes"][0].pop("side")                               # the name alone is enough
    assert sporty.prices(e)["sportybet_ng"] == (1.62, 4.2, 6.0)
    m["paused"] = True
    assert "sportybet_ng" not in sporty.prices(e)
    e["books"][1]["markets"][0]["outcomes"][2]["price"] = None
    assert sporty.prices(e) == {}


@pytest.mark.parametrize("kw,want", [
    ({}, ("home", 1.62, "Pinnacle")),
    ({"sporty_p": (1.52, 4.2, 6.0)}, None),                    # 0.2% over: inside the margin kept for late prices
    ({"sporty_p": (1.90, 4.2, 6.0)}, None),                    # 23% over: a mistake or another game, not an offer
    ({"sporty_p": (1.40, 4.2, 7.90)}, None),                   # the away side is over fair, but above 6.00
    ({"sporty_p": (1.40, 5.05, 6.0)}, ("draw", 5.05, "Pinnacle")),
    ({"pin": None, "exch": (1.56, 4.7, 7.4)}, ("home", 1.62, "Betfair Exchange")),
    ({"pin": None, "exch": (1.40, 3.0, 4.0)}, None),           # an exchange nobody is trading on yet says nothing
    ({"pin": None}, None),
    ({"sporty_p": None}, None),
])
def test_what_gets_listed(kw, want):
    got = sporty.choose(game(**kw), "sportybet_ng")
    assert (got and (got["sel"], got["price"], got["sharp"])) == want


def test_one_per_game_the_one_that_is_most_over_fair():
    got = sporty.choose(game(sporty_p=(1.58, 5.10, 6.0)), "sportybet_ng")
    assert got["sel"] == "draw"


# ---- a check ----

def test_a_check_asks_only_for_todays_games_and_costs_one_each(c):
    feed = Feed([game("g1"), game("g2", home="Leeds", away="Spurs", sporty_p=(1.45, 4.2, 6.0)), game("late", start="2026-12-27T15:00:00Z"), game("gone", start="2026-12-26T08:00:00Z")])
    sporty.check(c, feed, NOW)                                  # the first check also finds out which leagues SportyBet covers
    today = [q for q in feed.odds() if "pinnacle" in q["books"]]
    assert len(today) == 1 and today[0]["start_after"] == "2026-12-26T09:00:00Z" and today[0]["start_before"] == "2026-12-27T00:00:00Z" and today[0]["markets"] == "moneyline_3way"
    assert set(today[0]["books"].split(",")) == {"sportybet_ng", "pinnacle", "betfair_ex_uk"}
    p = picks(c)
    assert [(x["eid"], x["home"], x["sel"], x["price"], x["sharp"]) for x in p] == [("g1", "Arsenal", "home", 1.62, "Pinnacle")] and p[0]["league"] == "EPL"
    last = sporty.last(c)
    assert last["games"] == 2 and last["listed"] == 1 and not last["error"]
    assert sporty.used(c, NOW) == feed.cost == 3                # one to find the league, two games


def test_leagues_without_sportybet_are_not_asked_again_for_two_weeks(c):
    feed = Feed([game("g1"), game("x", league="tiny", sporty_p=None)])
    sporty.check(c, feed, NOW)
    leagues = lambda: [q["league"] for q in feed.odds() if "league" in q]      # the rest ask for final scores
    first = leagues()
    assert first.count("tiny") == 1 and first.count("empty_league") == 1 and first.count("epl") == 2
    assert all(q["books"] == "sportybet_ng" and q["limit"] == "1" for q in feed.odds() if q["league"] != "epl")      # finding out costs nothing where he is not listed
    feed.asked.clear()
    sporty.check(c, feed, NOW + dt.timedelta(days=1))
    assert leagues() == ["epl"]
    feed.asked.clear()
    sporty.check(c, feed, NOW + dt.timedelta(days=15))
    assert "tiny" in leagues()


def test_the_first_listing_is_kept_and_the_latest_price_shown_beside_it(c):
    sporty.check(c, Feed([game()]), NOW)
    first = picks(c)[0]
    sporty.check(c, Feed([game(sporty_p=(1.50, 4.2, 6.0))]), NOW + dt.timedelta(hours=2))
    p = picks(c)
    assert len(p) == 1 and p[0]["price"] == 1.62 and p[0]["made_at"] == first["made_at"] and p[0]["fair_p"] == first["fair_p"]
    assert p[0]["now_price"] == 1.50 and p[0]["seen_at"] > first["seen_at"]
    sporty.check(c, Feed([game(sporty_p=None)]), NOW + dt.timedelta(hours=3))
    assert picks(c)[0]["now_price"] is None                     # SportyBet has taken the price down


def test_it_stops_when_the_months_checks_are_used(c):
    set_setting(c, "sporty_used_2026-12", str(sporty.MONTHLY - sporty.RESERVE))
    feed = Feed([game()])
    sporty.check(c, feed, NOW)
    assert not feed.odds() and "used up" in sporty.last(c)["error"] and "1 January" in sporty.last(c)["error"]
    assert sporty.used(c, dt.datetime(2027, 1, 1, 0, 5, tzinfo=dt.timezone.utc)) == 0


def test_the_feeds_own_count_wins_when_it_says_there_are_none_left(c):
    class Out(Exception):
        class response:
            status_code, text = 429, '{"error": "quota_exceeded", "message": "This call costs 1 credits and the key has 0 left."}'

    class Empty(Feed):
        def __call__(self, url, headers=None):
            if "/odds" in url:
                raise Out("429 Client Error")
            return super().__call__(url, headers)
    sporty.check(c, Empty([game()]), NOW)
    assert "used up" in sporty.last(c)["error"] and sporty.left(c, NOW) == 0


def test_a_refused_key_is_said_plainly_and_never_shown(c):
    set_setting(c, "sporty_key", "sk_secret_123")

    class No(Exception):
        class response:
            status_code, text = 401, '{"error": "unauthorized", "message": "API key is invalid or not tied to a subscription."}'

    def fetch(url, headers=None):
        raise No("401 Client Error: Unauthorized for url sk_secret_123")
    sporty.check(c, fetch, NOW)
    e = sporty.last(c)["error"]
    assert "refused" in e and "secret" not in e and "secret" not in sporty.probe(c, fetch, NOW)


def test_being_offline_is_said_in_plain_words(c):
    import requests

    def fetch(url, headers=None):
        raise requests.exceptions.ConnectionError("HTTPSConnectionPool(host='api.dino.markets', port=443): Max retries exceeded")
    sporty.check(c, fetch, NOW)
    assert "no connection" in sporty.last(c)["error"] and "HTTPS" not in sporty.last(c)["error"]


def test_one_league_failing_does_not_stop_the_rest(c):
    ev = [game("g1"), game("g2", league="laliga", home="Betis", away="Sevilla")]
    sporty.check(c, Feed(ev), NOW)
    c.execute("DELETE FROM sporty_picks")
    sporty.check(c, Feed(ev, fail={"epl"}), NOW + dt.timedelta(hours=1))
    assert [p["home"] for p in picks(c)] == ["Betis"] and "1 league" in sporty.last(c)["note"]


def test_no_sportybet_in_the_feed_is_said_plainly(c):
    sporty.check(c, Feed([game()], books=("sportybet_gh", "pinnacle")), NOW)
    assert "SportyBet Nigeria" in sporty.last(c)["error"] and not picks(c)


@pytest.mark.parametrize("have,want", [(("sportybet_gh", "sportybet_ng"), "sportybet_ng"), (("sportybet_gh", "sportybet"), "sportybet"), (("sportybet_gh", "sportybet_nigeria"), "sportybet_nigeria"), (("sportybet_gh", "sportybet_ke"), None)])
def test_sportybet_nigeria_is_found_under_any_likely_name_but_never_another_country(have, want):
    feed = Feed(books=have + ("pinnacle",))
    assert sporty._books(feed, "k") == (want, ["pinnacle"])


def test_the_found_name_is_the_one_used_everywhere(c):
    e = game()
    e["books"][0]["key"] = "sportybet"
    sporty.check(c, Feed([e], books=("sportybet", "pinnacle")), NOW)
    assert [p["home"] for p in picks(c)] == ["Arsenal"]
    done = game(status="finished", score={"home": "2", "away": "1"}, sporty_p=None, pin=None)
    feed = Feed([done], books=("sportybet", "pinnacle"))
    sporty.settle(c, feed, NOW + dt.timedelta(hours=9))
    assert feed.asked[0][1]["books"] == "sportybet" and picks(c)[0]["hg"] == 2      # an unknown name would be refused by the feed


def test_an_empty_league_list_is_a_problem_not_a_quiet_day(c):
    class NoLeagues(Feed):
        def __call__(self, url, headers=None):
            return '{"leagues": []}' if url.endswith("/leagues") else super().__call__(url, headers)
    sporty.check(c, NoLeagues([game()]), NOW)
    assert "leagues" in sporty.last(c)["error"]


def test_the_page_says_what_checking_again_really_costs(c):
    ev = [game("g1"), *[game(f"p{i}", home=f"H{i}", away=f"A{i}", sporty_p=None) for i in range(4)]]      # four games only Pinnacle has: they cost a check too
    sporty.check(c, Feed(ev), NOW)
    assert sporty.last(c)["games"] == 1 and sporty.last(c)["cost"] == 5
    assert "uses about 5 of your" in sporty.render(c, NOW)


def test_without_a_key_nothing_is_asked(c):
    set_setting(c, "sporty_key", "")
    feed = Feed([game()])
    sporty.check(c, feed, NOW)
    assert not feed.asked and "key" in sporty.last(c)["error"]


def test_progress_is_reported(c):
    seen = []
    sporty.check(c, Feed([game()]), NOW, progress=lambda d, n: seen.append((d, n)))
    assert seen and seen[-1][0] == seen[-1][1] and all(d <= n for d, n in seen)


# ---- the Test button ----

def test_the_test_button_says_what_the_key_really_gets(c):
    said = sporty.probe(c, Feed([game("g1", league="epl"), game("g2", league="epl", home="Leeds", away="Spurs", pin=None)]), NOW)
    assert said.startswith("OK") and "SportyBet Nigeria on 2 of 2" in said and "a sharp price on 1" in said
    said = sporty.probe(c, Feed([game(sporty_p=None)]), NOW)
    assert "no SportyBet Nigeria price" in said and not said.startswith("OK")
    feed = Feed([game("x", league="aaa_youth"), game("y", league="spain_la_liga")])
    assert sporty.probe(c, feed, NOW).startswith("OK") and feed.odds()[0]["league"] == "spain_la_liga"       # the big leagues first, whatever the feed calls them


# ---- grading ----

def listed(c, **kw):
    sporty.check(c, Feed([game(**kw)]), NOW)
    return picks(c)[0]


def test_scores_come_from_the_feed_for_free(c):
    listed(c)
    done = game(status="finished", score={"home": "2", "away": "1"}, sporty_p=None, pin=None)
    feed = Feed([done])
    sporty.settle(c, feed, NOW + dt.timedelta(hours=7))         # 15:00 kick-off, one hour in: too early, and a live price would cost a check
    assert not feed.asked
    sporty.settle(c, feed, NOW + dt.timedelta(hours=9))
    p = picks(c)[0]
    assert (p["hg"], p["ag"], p["void"]) == (2, 1, 0) and feed.cost == 0
    feed.asked.clear()
    sporty.settle(c, feed, NOW + dt.timedelta(hours=10))
    assert not feed.asked                                       # settled once, never asked again


@pytest.mark.parametrize("result", [{"ended_by": "extra_time", "shootout": None}, {"ended_by": "penalties", "shootout": {"home": "4", "away": "3"}}, {"ended_by": "walkover"}])
def test_a_score_after_extra_time_is_not_the_90_minute_result(c, result):
    listed(c)
    sporty.settle(c, Feed([game(status="finished", score={"home": "2", "away": "1"}, result=result, sporty_p=None, pin=None)]), NOW + dt.timedelta(hours=9))
    assert picks(c)[0]["void"] == 1 and sporty.record(c)["n"] == 0


def test_the_apps_own_results_fill_in_and_the_closing_price_judges_the_price_taken(c):
    listed(c, home="Arsenal FC", away="Fulham FC")
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, odds_h, odds_d, odds_a, odds_src) VALUES ('2026-12-26','E0','2627','Arsenal','Fulham',0,0,1.45,4.6,7.4,'AvgC')")
    sporty.settle(c, Feed([]), NOW + dt.timedelta(days=1))
    p = picks(c)[0]
    assert (p["hg"], p["ag"]) == (0, 0) and p["final_p"] == pytest.approx(0.66, abs=0.02)
    r = sporty.record(c)
    assert (r["n"], r["won"], r["back"], r["beat"], r["beat_n"]) == (1, 0, 0.0, 1, 1)


def test_a_womens_game_is_never_graded_with_the_mens_score(c):
    listed(c, home="Arsenal W", away="Fulham W")
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES ('2026-12-26','E0','2627','Arsenal','Fulham',0,3)")
    sporty.settle(c, Feed([]), NOW + dt.timedelta(days=1))
    assert picks(c)[0]["hg"] is None
    c.execute("UPDATE sporty_picks SET home='Arsenal', away='Fulham', league='England WSL'")
    sporty.settle(c, Feed([]), NOW + dt.timedelta(days=1))
    assert picks(c)[0]["hg"] is None      # only the league's name says it


@pytest.mark.parametrize("home, away", [("Willem II", "Heracles"), ("Celta B", "Sociedad B")])
def test_a_club_named_ii_or_a_second_team_in_its_own_league_is_priced_and_graded(c, home, away):
    c.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES ('2026-12-26','15:00','SP2',?,?)", (home, away))
    sporty.check(c, Feed([game("g1", league="segunda", home=home, away=away)]), NOW)
    assert c.execute("SELECT odds_h FROM fixtures").fetchone()[0] == 1.50
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES ('2026-12-26','SP2','2627',?,?,2,0)", (home, away))
    sporty.settle(c, Feed([]), NOW + dt.timedelta(days=1))
    assert (picks(c)[0]["hg"], picks(c)[0]["ag"]) == (2, 0)


def test_the_record_adds_up(c):
    rows = [("a", "home", 1.60, 0.65, 2, 0, 0, 0.64), ("b", "away", 2.10, 0.50, 1, 1, 0, 0.46), ("d", "draw", 3.60, 0.29, 1, 1, 0, None), ("e", "home", 1.90, 0.55, 3, 2, 1, 0.55), ("f", "home", 1.90, 0.55, None, None, 0, None)]
    for eid, sel, price, p, hg, ag, void, fin in rows:
        c.execute("INSERT INTO sporty_picks (eid, day, start, league, home, away, sel, price, fair_p, sharp, made_at, hg, ag, void, final_p) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (eid, "2026-12-20", "2026-12-20T15:00:00Z", "L", "H" + eid, "A" + eid, sel, price, p, "Pinnacle", "2026-12-20T09:00", hg, ag, void, fin))
    r = sporty.record(c)
    assert (r["n"], r["won"]) == (3, 2) and r["back"] == pytest.approx(100 * (1.60 + 3.60) / 3) and (r["beat"], r["beat_n"]) == (1, 2)


# ---- the page ----

def test_the_page_before_there_is_a_key_or_a_check(c):
    set_setting(c, "sporty_key", "")
    html = sporty.render(c, NOW)
    assert "dino.markets" in html and "/settings" in html and "Check now" not in html and "press Test" not in html
    set_setting(c, "sporty_key", "k")
    html = sporty.render(c, NOW)
    assert "Check now" in html and "not a tip" not in html.lower()


def test_the_page_lists_the_likeliest_first_with_the_lowest_price_worth_taking(c):
    sporty.check(c, Feed([game("g1", home="Leeds", away="Spurs", pin=(2.30, 3.4, 3.3), sporty_p=(2.50, 3.2, 3.1)), game("g2")]), NOW)
    html = sporty.render(c, NOW)
    assert html.index("Arsenal to win") < html.index("Leeds to win")
    p = picks(c)
    low = sporty.lowest(next(x for x in p if x["home"] == "Arsenal")["fair_p"])
    assert f"{low:.2f}" in html and low * next(x for x in p if x["home"] == "Arsenal")["fair_p"] >= 1.01 > (low - 0.01) * next(x for x in p if x["home"] == "Arsenal")["fair_p"]
    assert "2 of 2 games" in html and "15:00" in html and "Check again" in html


def test_a_price_that_has_dropped_says_skip(c):
    sporty.check(c, Feed([game()]), NOW)
    sporty.check(c, Feed([game(sporty_p=(1.50, 4.2, 6.0))]), NOW + dt.timedelta(hours=1))
    html = sporty.render(c, NOW + dt.timedelta(hours=1))
    assert "Skip it" in html and "1.50" in html


def test_a_started_game_leaves_the_list_and_waits_in_the_record(c):
    sporty.check(c, Feed([game()]), NOW)
    html = sporty.render(c, NOW + dt.timedelta(hours=7))
    assert "Skip it if the price is now below" not in html and "Waiting" in html


def test_the_record_card_says_when_it_is_too_early(c):
    for i in range(4):
        c.execute("INSERT INTO sporty_picks (eid, day, start, league, home, away, sel, price, fair_p, sharp, made_at, hg, ag, void, final_p) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (f"e{i}", "2026-12-20", "2026-12-20T15:00:00Z", "La Liga", f"Home {i}", f"Away {i}", "home", 1.40, 0.72, "Pinnacle", "2026-12-20T09:00", 1 if i else 0, 0, 0, 0.73))
    html = sporty.render(c, NOW)
    assert "3 of 4" in html and "105" in html and "4 of 100 finished" in html and "4 of 4 prices beat the final fair price" in html


def test_names_from_the_feed_cannot_break_the_page(c):
    sporty.check(c, Feed([game(home="<b>x</b>", away="A&B")]), NOW)
    html = sporty.render(c, NOW)
    assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt;" in html


# ---- what it leaves for the model ----

def test_an_unpriced_game_in_the_app_gets_the_sharp_price(c):
    c.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES ('2026-12-26','15:00','EX:ned.2','Arsenal FC','Fulham FC')")
    c.execute("INSERT INTO fixtures (date, time, league, home, away, odds_h, odds_d, odds_a) VALUES ('2026-12-26','15:00','E1','Leeds','Spurs',1.9,3.5,4.0)")
    sporty.check(c, Feed([game("g1"), game("g2", home="Leeds", away="Spurs")]), NOW)
    a, b = (tuple(r) for r in c.execute("SELECT odds_h, odds_d, odds_a FROM fixtures ORDER BY league DESC"))
    assert a == PIN and b == (1.9, 3.5, 4.0)                    # a price that is there already is left alone
    assert c.execute("SELECT COUNT(*) FROM ext_lines WHERE source='sharp price'").fetchone()[0] == 2


def test_a_womens_or_youth_game_never_prices_the_mens(c):
    c.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES ('2026-12-26','15:00','E0','Arsenal','Fulham')")
    sporty.check(c, Feed([game("g1", league="england_wsl"), game("g2", league="epl_u21")]), NOW)
    assert c.execute("SELECT odds_h FROM fixtures").fetchone()[0] is None
    sporty.check(c, Feed([game("g4", home="Arsenal W", away="Fulham W"), game("g5", home="Arsenal U21", away="Fulham U21")]), NOW)
    assert c.execute("SELECT odds_h FROM fixtures").fetchone()[0] is None      # the league's name does not always say it, the teams' names do
    c.execute("UPDATE fixtures SET time='20:00'")
    sporty.check(c, Feed([game("g3")]), NOW + dt.timedelta(hours=1))
    assert c.execute("SELECT odds_h FROM fixtures").fetchone()[0] is None      # same names, another kick-off: not the same game


def test_the_saved_price_becomes_the_closing_price_of_a_league_without_one(c):
    from scoresense import extlines
    c.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES ('2026-12-26','15:00','EX:ned.2','Arsenal','Fulham')")
    sporty.check(c, Feed([game()]), NOW)
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) VALUES ('2026-12-26','EX:ned.2','','Arsenal','Fulham',1,0)")
    assert "sharp price" in extlines.PREFER
    c.execute("UPDATE line_hist SET ts='2026-12-26T09:00'")
    assert extlines.fill_closing(c, "2026-12-20") == 1
    assert tuple(c.execute("SELECT odds_h, odds_src FROM matches").fetchone()) == (1.50, "saved:sharp price")


# ---- inside the app ----

@pytest.fixture
def app_(tmp_path, monkeypatch):
    from tests.test_web import seed, start
    monkeypatch.setattr(sporty, "PAUSE", 0)
    path = str(tmp_path / "w.db")
    seed(path)
    now = dt.datetime.now(dt.timezone.utc)
    midnight = (now.replace(tzinfo=None, hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(days=1)).replace(tzinfo=dt.timezone.utc)      # the tests run on UTC
    soon = sporty._stamp(now + (midnight - now) / 2)
    feed = Feed([game(start=soon), game("g2", home="Leeds", away="Spurs", start=soon, sporty_p=(1.40, 4.2, 6.0))])
    app, server, port = start(path, fetch_fn=feed)
    yield app, port, feed
    server.shutdown()


def _done(app, seconds=20):
    import time
    end = time.time() + seconds
    while app._sp["running"]:
        assert time.time() < end, "the check never finished"
        time.sleep(0.05)


def test_the_page_takes_the_value_pages_place_in_the_menu(app_):
    from tests.test_web import get
    app, port, feed = app_
    s, page, _ = get(port, "/sporty")
    assert s == 200 and "It needs a free key" in page and "href='/sporty'" in page and "href='/value'" not in page
    s, _, head = get(port, "/value")                            # an old link still leads somewhere
    assert s == 303 and head["Location"] == "/sporty"


def test_saving_the_key_tries_it_and_a_check_fills_the_page(app_):
    from tests.test_web import get, post, post_form
    app, port, feed = app_
    page = get(port, "/settings")[1]
    assert "name='sporty_key'" in page and "dino.markets" in page
    post_form(port, "/setting", {"sporty_key": " k "})
    page = get(port, "/settings")[1]
    assert "SportyBet Nigeria on 2 of 2" in page and "ends …k" in page
    s, _, head = post(port, "/sporty/check")
    assert s == 303 and head["Location"] == "/sporty"
    _done(app)
    page = get(port, "/sporty")[1]
    assert "1 of 2 games" in page and "Arsenal to win" in page and "Leeds" not in page
    c = app.conn()
    r = c.execute("SELECT last_status, last_run FROM sources WHERE kind='sporty'").fetchone()
    assert "2 games" in r[0] and "1 listed" in r[0] and r[1]
    c.close()


def test_a_wrong_key_is_said_on_the_settings_page(app_):
    from tests.test_web import get, post_form
    app, port, feed = app_

    class No(Exception):
        class response:
            status_code, text = 401, '{"error": "unauthorized", "message": "API key is invalid"}'

    def fetch(url, headers=None):
        raise No("401")
    app.fetch_fn = fetch
    post_form(port, "/setting", {"sporty_key": "wrong"})
    page = get(port, "/settings")[1]
    assert "the key was refused" in page


def test_the_first_refresh_of_the_day_checks_by_itself_and_later_ones_only_grade(app_):
    app, port, feed = app_
    c = app.conn()
    set_setting(c, "sporty_key", "k")
    app._sporty_job(auto=True)
    assert len(picks(c)) == 1
    cost = feed.cost
    feed.asked.clear()
    app._sporty_job(auto=True)
    assert feed.cost == cost and not [q for q in feed.odds() if "league" in q]
    c.execute("UPDATE sources SET enabled=0 WHERE kind='sporty'")
    c.execute("DELETE FROM settings WHERE key='sporty_last'")
    c.commit()
    feed.asked.clear()
    app._sporty_job(auto=True)
    assert not feed.asked                                       # turned off in Settings: nothing is asked
    c.close()


def test_the_main_refresh_never_waits_for_it_or_calls_it_unknown(c):
    from scoresense import loader, sources
    src = next(s for s in sources.load_sources(c) if s["kind"] == "sporty")
    rep = loader.refresh(c, sources=[src], fetch=lambda *a, **k: pytest.fail("asked"))
    assert src["name"] not in rep.status and not rep.errors


def test_the_test_button_and_the_status_pill_know_it(c):
    from scoresense import sources, statusbar
    src = next(s for s in sources.load_sources(c) if s["kind"] == "sporty")
    now = dt.datetime.now(dt.timezone.utc)
    assert sources.probe(src, fetch=Feed([game(start=sporty._stamp(now + dt.timedelta(hours=3)))]), fetch_conn=c).startswith("OK")
    set_setting(c, "sporty_key", "")
    pill = next(p for p in statusbar.pills(c) if p["name"] == "SportyBet")
    assert pill["note"] == "no key"


def test_the_key_stays_out_of_the_backup(app_):
    import io
    import zipfile
    app, port, _ = app_
    c = app.conn()
    set_setting(c, "sporty_key", "SECRETKEY9")
    c.close()
    z = zipfile.ZipFile(io.BytesIO(app.backup_zip()))
    assert "SECRETKEY9" not in b"".join(z.read(n) for n in z.namelist()).decode()


def test_it_can_be_found_with_the_search_bar(app_):
    from tests.test_web import get
    app, port, _ = app_
    found = {g["g"]: [i["t"] for i in g["items"]] for g in json.loads(get(port, "/search?q=sportybet")[1])["groups"]}
    assert "SportyBet prices" in found["Pages and settings"] and "SportyBet price key" in found["Pages and settings"]

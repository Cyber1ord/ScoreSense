import json
import random

import pytest

from scoresense import apifootball, bbinjuries, housekeeping, learn, mymodel, pricecheck as pc
from scoresense.db import connect, init_schema


@pytest.fixture
def conn():
    c = connect(":memory:"); init_schema(c)
    return c


def row(home="Middlesbrough", away="Portsmouth", blend=(.60, .24, .16), day="2999-01-01", over=.55):
    bd = [{"title": "Result", "rows": [{"label": "Home win", "p": blend[0]}, {"label": "Away win", "p": blend[2]}, {"label": "Home or draw", "p": blend[0] + blend[1]}]},
          {"title": "Team to score", "rows": [{"label": "Home team to score", "p": .85}]}]
    return {"date": day, "home": home, "away": away, "blend": blend, "m_h": blend[0], "over25_mkt": over, "breakdown": bd}


# ---- the right game
def test_slip_spellings_find_the_apps_game_and_two_possible_games_find_none(conn):
    rows = [row(), row("Coventry", "Man United"), row("West Brom", "Sheffield United"), row("Ath Madrid", "Barcelona"), row("AEK", "Volos NFC"), row("Fleetwood Town", "Everton")]
    at = lambda h, a: (pc.find_game(conn, rows, h, a) or {}).get("home")
    assert at("Middlesbrough FC", "Portsmouth FC") == "Middlesbrough" and at("Coventry City", "Manchester United") == "Coventry"
    assert at("West Bromwich Albion", "Sheffield United") == "West Brom" and at("AEK Athens", "Volos NPS") == "AEK" and at("Eleetwood Town", "Everton") == "Fleetwood Town"
    assert at("Atletico Madrid", "Barcelona") == "Ath Madrid"
    assert at("Real Madrid", "Barcelona") is None and at("Coventry City", "Man City") is None and at("Portsmouth", "Middlesbrough") is None
    twice = [row("Inter", "Milan"), row("Inter Miami", "Milan Futuro")]
    assert pc.find_game(None, twice, "Inter FC", "Milan FC")["home"] == "Inter"
    assert pc.find_game(None, [row("Union North", "X"), row("Union South", "X")], "Union", "X") is None


# ---- 1UP and 2UP
def test_a_slip_leg_on_a_womens_or_youth_side_is_not_priced_as_the_first_team():
    rows = [dict(row(), home="Arsenal", away="Chelsea")]
    assert pc.find_game(None, rows, "Arsenal FC", "Chelsea FC") is rows[0]
    assert pc.find_game(None, rows, "Arsenal U21", "Chelsea U21") is None and pc.find_game(None, rows, "Arsenal W", "Chelsea W") is None


def test_early_payout_chances_match_a_simulation_of_the_goals():
    rnd, mk = random.Random(3), (.55, .25, .20)
    lh, la = pc.goal_means(mk, .55)
    assert pc._hda(lh, la)[0] / (1 - pc._hda(lh, la)[1]) == pytest.approx(.55 / .75, abs=1e-4)       # home's share of the wins is the market's

    def goals(m):
        import math
        k, p = 0, rnd.random()
        while p > math.exp(-m):
            k, p = k + 1, p * rnd.random()
        return k
    n, up1, up2, dc1 = 60000, 0, 0, 0
    for _ in range(n):
        g = [1] * goals(lh) + [-1] * goals(la); rnd.shuffle(g)
        lead = best = 0
        for x in g:
            lead += x; best = max(best, lead)
        up1 += lead <= 0 and best >= 1; up2 += lead <= 0 and best >= 2; dc1 += lead < 0 and best >= 1
    assert pc.led_but_failed(lh, la, 1, lambda d: d > 0) == pytest.approx(up1 / n, abs=.005)
    assert pc.led_but_failed(lh, la, 2, lambda d: d > 0) == pytest.approx(up2 / n, abs=.003)
    assert pc.led_but_failed(lh, la, 1, lambda d: d >= 0) == pytest.approx(dc1 / n, abs=.004)


def test_1up_is_worth_more_than_the_win_and_2up_sits_between():
    r = row()
    one, two, dc = (pc.early_payout(r, m, p) for m, p in (("Win with 1UP", "Home"), ("Win with 2UP", "Home"), ("Double chance 1UP", "Home or Draw")))
    assert .60 < two < one < dc < 1 and .68 < one < .76
    assert pc.early_payout(r, "Win/Draw/Win", "Home") is None and pc.early_payout({"blend": None}, "Win with 1UP", "Home") is None


@pytest.mark.parametrize("blend", [(.872, .081, .047), (.889, .082, .029), (.95, .035, .015), (.03, .10, .87), (.40, .20, .40), (.20, .45, .35)])
@pytest.mark.parametrize("over", [None, .35, .75])
def test_every_kind_of_game_gets_a_1up_chance_heavy_favourites_too(blend, over):
    for side, w in (("Home", blend[0]), ("Away", blend[2])):
        p = pc.early_payout(row(blend=blend, over=over), "Win with 1UP", side)
        assert w < p <= .99


# ---- the verdict
def test_each_leg_gets_a_fair_price_and_a_verdict_and_the_ticket_adds_up(conn):
    legs = [("Middlesbrough FC", "Portsmouth", "Win/Draw/Win", "Home", p) for p in (1.70, 1.60, 1.50, 2.10)] + [("Nobody", "Else", "Win/Draw/Win", "Home", 1.5)]
    res = pc.check(conn, [row()], legs)
    assert [x["state"] for x in res["legs"]] == ["good", "usual", "poor", "check", "none"]
    a = res["legs"][0]
    assert a["fair"] == pytest.approx(1 / .6) and a["edge"] == pytest.approx(.02) and a["kind"] == "market" and a["home"] == "Middlesbrough"
    assert res["known"] == 3 and res["back"] == pytest.approx(1.02 * .96 * .90)                      # the unreal price and the unknown game are left out
    assert res["without"][0] is res["legs"][2] and res["without"][1] == pytest.approx(1.02 * .96)


def test_an_estimate_needs_a_margin_before_it_is_called_good(conn):
    leg = lambda price: pc.check(conn, [row()], [("Middlesbrough", "Portsmouth", "Team over 0.5", "Middlesbrough O0.5", price)])["legs"][0]
    assert leg(1.19)["kind"] == "estimate" and leg(1.19)["label"] == "About fair" and leg(1.23)["label"] == "Looks good"


def test_a_game_that_has_kicked_off_is_not_judged(conn):
    conn.execute("INSERT INTO fixtures VALUES ('2026-12-01','15:00','E1','Middlesbrough','Portsmouth',1.6,4,6)")
    x = pc.check(conn, [row(day="2026-12-01")], [("Middlesbrough", "Portsmouth", "Win/Draw/Win", "Home", 1.7)])["legs"][0]
    assert x["label"] == "Already started" and x["edge"] is None


def test_basketball_uses_the_bookmakers_price(conn):
    res = pc.check(conn, [], [("Milwaukee Bucks", "Phoenix Suns", "Basketball winner", "Away", 1.38)], bb_price=lambda h, a: .30)
    assert res["legs"][0]["p"] == pytest.approx(.70) and res["legs"][0]["kind"] == "market"


def test_the_card_escapes_names_and_says_when_the_apps_prices_are_old(conn):
    html = pc.render(pc.check(conn, [], [("<b>x</b>", "y", "Win/Draw/Win", "Home", 1.5)]), feed_age_h=30)
    assert "<b>x</b>" not in html and "&lt;b&gt;x" in html and "30 hours old" in html and "No fair price" in html


def test_old_1up_chances_saved_as_plain_wins_are_cleared_once(conn):
    conn.execute("DELETE FROM my_picks")
    for m in ("Win with 1UP", "Win/Draw/Win"):
        conn.execute("INSERT INTO my_picks (ticket,home,away,market,pick,odds,result,model_p) VALUES ('t','A','B',?,'Home',1.5,'Won',.6)", (m,))
    housekeeping.run(conn, "2026-12-22")
    assert dict(conn.execute("SELECT market, model_p FROM my_picks").fetchall()) == {"Win with 1UP": None, "Win/Draw/Win": .6}
    conn.execute("UPDATE my_picks SET model_p=.7 WHERE market='Win with 1UP'"); housekeeping.run(conn, "2026-12-22")
    assert conn.execute("SELECT model_p FROM my_picks WHERE market='Win with 1UP'").fetchone()[0] == .7


# ---- injuries
NBA = json.dumps({"injuries": [{"displayName": "Atlanta Hawks", "injuries": [
    {"status": "Out", "athlete": {"displayName": "A Player"}, "details": {"type": "Achilles", "side": "Left", "returnDate": "2027-01-10"}},
    {"status": "Day-To-Day", "athlete": {"displayName": "B Player"}, "details": {"type": "Ankle", "side": "Not Specified"}}]}]})


def test_nba_injuries_are_saved_per_day_and_shown_only_for_games_close_to_the_list(conn):
    get = lambda url, headers=None: NBA if "/nba/" in url else json.dumps({"injuries": []})
    assert bbinjuries.run(conn, get, "2026-12-22") == (2, [])
    assert bbinjuries.run(conn, get, "2026-12-22")[0] == 2 and conn.execute("SELECT COUNT(*) FROM bb_injuries").fetchone()[0] == 2
    g = bbinjuries.for_game(conn, "2026-12-23", "Atlanta Hawks", "Boston Celtics")
    assert [x[:3] for x in g["home"]] == [("A Player", "Out", "Left Achilles"), ("B Player", "Day-To-Day", "Ankle")] and g["away"] == []
    assert bbinjuries.for_game(conn, "2026-12-30", "Atlanta Hawks", "Boston Celtics") is None and bbinjuries.for_game(conn, "2026-12-23", "X", "Y") is None

    def broken(url, headers=None):
        raise OSError("down")
    n, errs = bbinjuries.run(conn, broken, "2026-12-22")
    assert n == 0 and len(errs) == 2 and conn.execute("SELECT COUNT(*) FROM bb_injuries").fetchone()[0] == 2      # a failed read keeps the last list


GOOD, RAPIDKEY = "0123456789abcdef0123456789abcdef", "abcdef0123mshabcdef0123456789p1abcdjsn0123456789ab"
NO_KEY = json.dumps({"errors": {"token": "Error/Missing application key. Go to https://www.api-football.com/documentation-v3"}, "response": []})


def test_a_pasted_key_is_cleaned_and_an_odd_one_is_described_without_being_shown():
    assert apifootball.clean_key(' "x-apisports-key: 0123456789ABCDEF0123456789abcdef"\n') == GOOD
    assert apifootball.shape(GOOD) == "" and apifootball.shape(RAPIDKEY) == ""
    assert "has 10 characters" in apifootball.shape("hello12345") and "letters after f" in apifootball.shape("z" * 32)


def test_a_refused_key_says_what_is_wrong_with_it_and_where_to_find_the_right_one(conn):
    sent = []

    def get(url, headers=None):
        sent.append((url, headers))
        return NO_KEY
    said = apifootball.probe(conn, get, "hello12345", "2026-12-22")
    assert "something else was copied" in said and "My Access" in said and "hello12345" not in said
    assert "right look" in apifootball.probe(conn, get, GOOD, "2026-12-22")
    _, _, errs = apifootball.run(conn, get, "2026-12-22", GOOD)
    assert len(errs) == 1 and "right look" in errs[0] and all(h == {"x-apisports-key": GOOD} for _, h in sent[1:])      # only the header their guide allows


def test_a_rapidapi_key_goes_to_rapidapi(conn):
    sent = []

    def get(url, headers=None):
        sent.append((url, headers))
        return json.dumps({"errors": [], "response": ["Africa/Lagos"]})
    assert apifootball.probe(conn, get, RAPIDKEY, "2026-12-22").startswith("OK: RapidAPI")
    apifootball.run(conn, get, "2026-12-22", RAPIDKEY)
    assert all(u.startswith("https://api-football-v1.p.rapidapi.com/v3/") and h["x-rapidapi-key"] == RAPIDKEY for u, h in sent)

    def closed(url, headers=None):
        raise OSError(f"403 Client Error: Forbidden for {RAPIDKEY}")
    said = apifootball.probe(conn, closed, RAPIDKEY, "2026-12-22")
    assert "free plan" in said and RAPIDKEY not in said

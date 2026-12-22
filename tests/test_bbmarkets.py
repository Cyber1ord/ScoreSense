import json
from datetime import datetime, timedelta, timezone

from scoresense import bbmarkets, oddsapi

M = {"p_home": 0.62, "pts_h": 112.0, "pts_a": 108.0, "total": 220.0, "sd_total": 18.0, "margin": 4.0, "sd_margin": 12.0}


def test_options_without_a_bookmaker_show_the_model_only_with_fair_odds():
    rows = bbmarkets.options(M)
    assert {r["group"] for r in rows} == {"Winner", "Total points", "Handicap", "Team totals"}
    assert all(r["edge"] is None and r["odds"] is None for r in rows)
    over, under = [r for r in rows if r["group"] == "Total points"]
    assert abs(over["p"] + under["p"] - 1) < 1e-9 and over["label"].endswith(".5") and abs(over["p"] - 0.5) < 0.05
    assert abs(over["fair"] - 1 / over["p"]) < 1e-9


def test_with_a_price_the_chance_is_the_markets_and_the_gap_is_half_the_apps_distance():
    odds = {"odds_h": 2.0, "odds_a": 2.0}
    lines = {"total": (210.5, 1.90, 1.90), "spread": (-2.5, 1.90, 1.90)}
    rows = {r["label"]: r for r in bbmarkets.options(M, odds, lines)}
    home = rows["Home win"]
    assert home["p_market"] == 0.5 and home["p"] == 0.5 and home["p_model"] == 0.62 and abs(home["edge"] - 0.06) < 1e-9
    assert rows["Over 210.5"]["odds"] == 1.90 and rows["Over 210.5"]["edge"] > 0 > rows["Under 210.5"]["edge"]
    assert rows["Home -2.5"]["p_model"] > 0.5 > rows["Away +2.5"]["p_model"]


def test_a_possible_miss_needs_long_odds_a_real_gap_and_a_real_price():
    base = dict(odds=3.4, edge=0.07, p=0.34)
    assert bbmarkets.is_miss(base)
    assert not bbmarkets.is_miss(dict(base, odds=1.9)) and not bbmarkets.is_miss(dict(base, edge=0.01))
    assert not bbmarkets.is_miss(dict(base, odds=None, edge=None)) and not bbmarkets.is_miss(dict(base, p=0.1))


def test_total_and_handicap_lines_are_read_at_the_line_most_bookmakers_offer():
    soon = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def bk(total, over, under, pt, ph, pa):
        return {"markets": [
            {"key": "h2h", "outcomes": [{"name": "A", "price": 1.5}, {"name": "B", "price": 2.6}]},
            {"key": "totals", "outcomes": [{"name": "Over", "price": over, "point": total}, {"name": "Under", "price": under, "point": total}]},
            {"key": "spreads", "outcomes": [{"name": "A", "price": ph, "point": pt}, {"name": "B", "price": pa, "point": -pt}]}]}
    ev = [{"commence_time": soon, "home_team": "A", "away_team": "B",
           "bookmakers": [bk(220.5, 1.9, 1.9, -4.5, 1.9, 1.9), bk(220.5, 1.8, 2.0, -4.5, 1.8, 2.0), bk(222.5, 1.9, 1.9, -5.5, 1.9, 1.9)]}]
    g = oddsapi.parse_bb_events(json.dumps(ev), "NBA")[0]
    assert g["lines"]["total"] == (220.5, 1.85, 1.95) and g["lines"]["spread"] == (-4.5, 1.85, 1.95)

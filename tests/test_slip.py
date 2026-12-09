from scoresense.slip import build_slip


def row(home, p, odds, unseen=(), date="2025-06-01"):
    h, d, a = p
    return {"date": date, "time": "15:00", "league": "E0", "home": home, "away": "Z", "unseen": list(unseen),
            "markets": {"h": h, "d": d, "a": a}, "odds": dict(zip("hda", odds)) if odds else None}


ROWS = [row("A", (0.70, 0.20, 0.10), (1.4, 5.0, 9.0)),
        row("B", (0.60, 0.25, 0.15), (1.6, 4.0, 6.0)),
        row("C", (0.30, 0.30, 0.40), (3.5, 3.4, 2.9)),
        row("D", (0.65, 0.20, 0.15), None),                       # no odds: cannot be priced
        row("E", (0.80, 0.10, 0.10), (1.2, 7.0, 12.0), unseen=["E"])]  # unknown team: never used


def test_stops_when_target_reached_and_multiplies_odds_and_chances():
    s = build_slip(ROWS, target=2.0, risk="safe")
    assert [p["home"] for p in s["picks"]] == ["A", "B"]          # most likely first
    assert s["odds"] == 1.4 * 1.6 and abs(s["chance"] - 0.7 * 0.6) < 1e-9 and s["reached"]


def test_skips_matches_without_odds_or_with_unknown_teams():
    s = build_slip(ROWS, target=1000, risk="safe")
    assert {p["home"] for p in s["picks"]} == {"A", "B", "C"} and not s["reached"]


def test_max_picks_limits_the_slip():
    s = build_slip(ROWS, target=50, risk="safe", max_picks=2)
    assert len(s["picks"]) == 2 and not s["reached"]


def test_adventurous_prefers_value_over_certainty():
    safe = build_slip(ROWS, target=1.1, risk="safe")["picks"][0]
    bold = build_slip(ROWS, target=1.1, risk="adventurous")["picks"][0]
    assert safe["home"] == "A" and bold["pick"] == "2" and bold["home"] == "C"   # 0.40 * 2.9 = best value


def test_date_window_and_empty_input():
    rows = ROWS + [row("F", (0.9, 0.05, 0.05), (1.1, 8, 15), date="2025-06-09")]
    assert "F" not in [p["home"] for p in build_slip(rows, 100, "safe", last_date="2025-06-03")["picks"]]
    assert build_slip([], 5, "balanced") == {"picks": [], "odds": 1.0, "chance": 1.0, "reached": False}


def mrow(home, app, market, odds):
    r = row(home, app, odds)
    r["m_h"], r["m_d"], r["m_a"] = market
    return r


def test_follow_market_uses_market_chances_even_without_a_model():
    nomodel = {"date": "2025-06-01", "time": "20:00", "league": "OA:UEFA Champions League", "home": "X", "away": "Y", "unseen": [],
               "markets": None, "odds": {"h": 1.5, "d": 4.0, "a": 6.0}, "m_h": 0.62, "m_d": 0.22, "m_a": 0.16}
    s = build_slip([nomodel], 1.2, "safe", source="market")
    assert [(p["key"], p["source"], round(p["chance"], 2)) for p in s["picks"]] == [("h", "market", 0.62)]
    assert build_slip([nomodel], 1.2, "safe", source="app")["picks"] == []


def test_agree_only_keeps_games_where_both_pick_the_same_result():
    same = mrow("A", (0.60, 0.25, 0.15), (0.55, 0.25, 0.20), (1.6, 4.0, 6.0))
    differ = mrow("B", (0.20, 0.30, 0.50), (0.55, 0.25, 0.20), (1.7, 4.0, 5.0))
    s = build_slip([same, differ], 1.2, "adventurous", source="agree")
    assert [p["home"] for p in s["picks"]] == ["A"] and s["picks"][0]["key"] == "h"   # adventurous style is ignored: the agreed result only

from scoresense.slip import build_slip


def row(home, p, odds, unseen=(), date="2025-06-01"):
    h, d, a = p
    return {"date": date, "time": "15:00", "league": "E0", "home": home, "away": "Z", "unseen": list(unseen),
            "markets": {"h": h, "d": d, "a": a}, "odds": dict(zip("hda", odds)) if odds else None}


ROWS = [row("A", (0.92, 0.05, 0.03), (1.08, 9.0, 15.0)),
        row("B", (0.88, 0.08, 0.04), (1.12, 8.0, 12.0)),
        row("C", (0.07, 0.06, 0.87), (14.0, 12.0, 1.1)),
        row("D", (0.65, 0.20, 0.15), None),                       # no odds: cannot be priced
        row("E", (0.80, 0.10, 0.10), (1.2, 7.0, 12.0), unseen=["E"])]  # unknown team: never used


def test_stops_when_target_reached_and_multiplies_odds_and_chances():
    s = build_slip(ROWS, target=2.0, risk="safe")
    assert [p["home"] for p in s["picks"]] == ["A", "B", "C"][:len(s["picks"])] and s["picks"][0]["home"] == "A"   # most likely first
    assert s["reached"] is False or s["odds"] >= 2.0
    s = build_slip(ROWS, target=1.2, risk="safe")
    assert [p["home"] for p in s["picks"]] == ["A", "B"]
    assert abs(s["odds"] - 1.08 * 1.12) < 1e-9 and abs(s["chance"] - 0.92 * 0.88) < 1e-9 and s["reached"]


def test_skips_matches_without_odds_or_with_unknown_teams():
    s = build_slip(ROWS, target=1000, risk="safe")
    assert {p["home"] for p in s["picks"]} == {"A", "B", "C"} and not s["reached"]


def test_max_picks_limits_the_slip():
    s = build_slip(ROWS, target=50, risk="safe", max_picks=2)
    assert len(s["picks"]) == 2 and not s["reached"]


def test_adventurous_prefers_value_over_certainty():
    safe = build_slip(ROWS, target=1.1, risk="safe")["picks"][0]
    bold = build_slip(ROWS, target=1.1, risk="adventurous")["picks"][0]
    assert safe["home"] == "A" and bold["home"] in ("A", "B", "C") and bold["chance"] >= 0.85


def test_date_window_and_empty_input():
    rows = ROWS + [row("F", (0.9, 0.05, 0.05), (1.1, 8, 15), date="2025-06-09")]
    assert "F" not in [p["home"] for p in build_slip(rows, 100, "safe", last_date="2025-06-03")["picks"]]
    assert build_slip([], 5, "balanced") == {"picks": [], "odds": 1.0, "chance": 1.0, "reached": False}


def test_nothing_under_85_percent_is_ever_put_on_a_slip():
    weak = [row("W1", (0.70, 0.20, 0.10), (1.4, 5.0, 9.0)), row("W2", (0.84, 0.10, 0.06), (1.2, 7.0, 12.0))]
    for risk in ("safe", "balanced", "adventurous"):
        for src in ("app", "market", "agree"):
            assert build_slip(weak, 1.1, risk, source=src)["picks"] == []
        assert all(p["chance"] >= 0.85 for p in build_slip(ROWS, 100, risk)["picks"])


def mrow(home, app, market, odds):
    r = row(home, app, odds)
    r["m_h"], r["m_d"], r["m_a"] = market
    return r


def test_follow_market_uses_market_chances_even_without_a_model():
    nomodel = {"date": "2025-06-01", "time": "20:00", "league": "OA:UEFA Champions League", "home": "X", "away": "Y", "unseen": [],
               "markets": None, "odds": {"h": 1.5, "d": 4.0, "a": 6.0}, "m_h": 0.88, "m_d": 0.08, "m_a": 0.04}
    s = build_slip([nomodel], 1.2, "safe", source="market")
    assert [(p["key"], p["source"], round(p["chance"], 2)) for p in s["picks"]] == [("h", "market", 0.88)]
    assert build_slip([nomodel], 1.2, "safe", source="app")["picks"] == []


def test_agree_only_keeps_games_where_both_pick_the_same_result():
    same = mrow("A", (0.90, 0.07, 0.03), (0.88, 0.08, 0.04), (1.1, 8.0, 12.0))
    differ = mrow("B", (0.03, 0.07, 0.90), (0.88, 0.08, 0.04), (1.7, 4.0, 5.0))
    s = build_slip([same, differ], 1.2, "adventurous", source="agree")
    assert [p["home"] for p in s["picks"]] == ["A"] and s["picks"][0]["key"] == "h"   # adventurous style is ignored: the agreed result only


def test_count_build_takes_the_most_likely_picks_and_never_pads():
    from scoresense.slip import count_build, football_candidates
    rows = [{"date": "2030-01-02", "time": "15:00", "league": "E0", "home": h, "away": "X", "odds": {"h": 1.3, "d": 4, "a": 8}, "unseen": [],
             "markets": {"h": p, "d": .1, "a": .1}, "breakdown": [{"rows": [{"label": "Home win", "p": p, "src": "App"}, {"label": "Over 0.5 goals", "p": .99, "src": "App"},
                                                                          {"label": "Home or draw", "p": p + .05, "src": "App"}]}]}
            for h, p in (("A", .82), ("B", .86), ("C", .5))]
    cands = football_candidates(rows, "mine", .8)
    assert [c["home"] for c in cands] == ["A", "B"] and all(c["label"] == "Home or draw" and not c["real"] for c in cands)   # .99 is capped out, C is under the floor
    s = count_build(cands, 5)
    assert len(s["picks"]) == 2 and s["short"] and s["picks"][0]["home"] == "B"
    assert not count_build(cands, 1)["short"] and len(count_build(cands, 1)["picks"]) == 1
    only = football_candidates(rows, "market", .8)
    assert only == []        # m_h etc. absent: the market line cannot be used

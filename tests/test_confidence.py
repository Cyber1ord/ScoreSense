from scoresense import confidence


def test_grade_follows_the_chance_and_loses_points_for_risk_and_poor_data():
    assert confidence.grade(0.92)["letter"] == "A"
    assert confidence.grade(0.74)["letter"] == "C" or confidence.grade(0.74)["letter"] == "B"
    assert confidence.grade(0.50)["letter"] == "D"
    clean = confidence.grade(0.88)
    risky = confidence.grade(0.88, risk={"score": 4, "level": "High"}, review=55)
    assert risky["score"] < clean["score"] and "risk" in " ".join(risky["why"]).lower() and "data" in " ".join(risky["why"]).lower()
    assert confidence.grade(0.88, risk={"score": 0, "level": "Low"}, review=95) == clean or confidence.grade(0.88, risk={"score": 0, "level": "Low"}, review=95)["score"] == clean["score"]
    assert confidence.grade(0.0)["score"] == 0 and confidence.grade(1.0)["score"] <= 100


def test_a_higher_chance_never_gets_a_lower_grade_all_else_equal():
    order = "ABCD"
    last = -1
    for p in (0.95, 0.85, 0.75, 0.65, 0.55, 0.40):
        i = order.index(confidence.grade(p)["letter"])
        assert i >= last
        last = i


def test_ticket_summary_names_the_weakest_leg_and_shows_what_fewer_legs_would_give():
    legs = [{"id": "a", "p": 0.92, "score": 92}, {"id": "b", "p": 0.80, "score": 80}, {"id": "c", "p": 0.70, "score": 70}]
    s = confidence.ticket(legs)
    assert abs(s["all_win"] - 0.92 * 0.80 * 0.70) < 1e-9
    assert s["weakest"]["id"] == "c" and abs(s["without_weakest"] - 0.92 * 0.80) < 1e-9
    assert [round(x["chance"], 4) for x in s["by_legs"]] == [0.92, round(0.92 * 0.80, 4), round(0.92 * 0.80 * 0.70, 4)]
    assert s["too_long"] is False
    long_ = confidence.ticket([{"id": str(i), "p": 0.85, "score": 85 - i} for i in range(8)])
    assert long_["too_long"] is True and abs(long_["by_legs"][4]["chance"] - 0.85 ** 5) < 1e-9
    assert confidence.ticket([]) is None and confidence.ticket([{"id": "x", "p": 0.9, "score": 90}])["without_weakest"] is None

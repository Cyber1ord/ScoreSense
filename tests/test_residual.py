import json
import random

from scoresense import ainews, residual, risk
from scoresense.db import connect, init_schema


def db(tmp_path):
    c = connect(str(tmp_path / "r.db")); init_schema(c); residual.ensure(c); ainews.ensure(c)
    return c


def test_features_are_neutral_without_rest_data():
    assert residual.feats(None, None)[:3] == [0.0, 0.0, 0.0]
    assert residual.feats(2, 9)[1] == 1.0 and residual.feats(2, 9)[2] == 0.0


def test_correction_stays_off_when_rest_days_carry_no_information(tmp_path):
    """Results drawn from the market's own chances: nothing to find, so the walk-forward test must not switch the correction on."""
    random.seed(4)
    data = []
    for i in range(2500):
        k = (0.45, 0.28, 0.27)
        y = random.choices([0, 1, 2], k)[0]
        data.append(("2026-01-01", k, y, residual.feats(random.randint(2, 9), random.randint(2, 9)), {}))
    ev = residual.evaluate(None, data)
    assert ev["n"] >= residual.MIN_TEST and ev["live"] is False


def test_correction_switches_on_when_a_feature_really_helps():
    random.seed(7)
    data = []
    for i in range(3000):
        rd = random.randint(1, 10) - random.randint(1, 10)
        k = (0.40, 0.28, 0.32)
        ph = 0.40 + 0.03 * rd / 5                # the true home chance depends on rest, which the market line ignores
        y = random.choices([0, 1, 2], (ph, 0.28, 1 - ph - 0.28))[0]
        data.append(("2026-01-01", k, y, [rd / 7.0, 0.0, 0.0], {}))
    assert residual.evaluate(None, data)["live"] is True


def test_adjust_returns_the_market_unchanged_while_off(tmp_path):
    c = db(tmp_path)
    k = (0.5, 0.25, 0.25)
    assert residual.adjust(c, k, 2, 9, {}) == k and residual.adjust(c, None, 1, 1) is None


GOOD = json.dumps({"candidates": [{"content": {"parts": [{"text": '```json\n{"home_out": ["Saka (knee)"], "away_out": ["Rice (ill)", "Havertz (hamstring)"], '
                                                              '"home_key": 1, "away_key": 2, "note": "Arsenal missing two.", "found": true}\n```'}]}}]})


def test_ainews_parses_a_fenced_answer_and_logs_the_difference(tmp_path):
    c = db(tmp_path)
    c.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES ('2026-12-13','15:00','E0','Arsenal','Chelsea')"); c.commit()
    calls = []

    def post(url, headers, body):
        calls.append((url, headers, json.loads(body)))
        return GOOD
    n, status, errs = ainews.run(c, post, "2026-12-13", "KEY123")
    assert n == 1 and not errs
    assert calls[0][2]["tools"] == [{"google_search": {}}] and calls[0][1]["x-goog-api-key"] == "KEY123"
    g = ainews.for_game(c, "2026-12-13", "Arsenal", "Chelsea")
    assert g["home_n"] == 1 and g["away_n"] == 2 and g["away_out"][0].startswith("Rice")
    assert c.execute("SELECT value FROM sig_log WHERE feat='ai_diff'").fetchone()[0] == 1.0       # away minus home key players missing
    assert ainews.run(c, post, "2026-12-13", "KEY123")[0] == 0 and len(calls) == 1                # already read today: not asked again


def test_ainews_needs_a_key_and_survives_bad_answers(tmp_path):
    c = db(tmp_path)
    assert ainews.run(c, None, "2026-12-13", "")[0] == 0
    c.execute("INSERT INTO fixtures (date, time, league, home, away) VALUES ('2026-12-13','15:00','E0','A','B')"); c.commit()
    n, status, errs = ainews.run(c, lambda u, h, b: json.dumps({"candidates": [{"content": {"parts": [{"text": "no idea"}]}}]}), "2026-12-13", "K")
    assert n == 0 and errs


def test_risk_counts_ai_news_and_split_sources():
    base = {"markets": {"h": 0.5, "d": 0.25, "a": 0.25}, "m_h": 0.5, "m_d": 0.25, "m_a": 0.25, "odds": {"h": 2.0}, "recent_h": 40, "recent_a": 40}
    quiet = risk.assess(base)["score"]
    hot = risk.assess(dict(base, ai={"home_n": 3, "away_n": 1, "home_out": [], "away_out": [], "note": ""}, split=True))
    assert hot["score"] >= quiet + 3 and any("AI news check" in r for r in hot["reasons"]) and any("split" in r for r in hot["reasons"])


def test_goal_factors_are_neutral_without_absences_and_capped():
    assert ainews.goal_factors(0, 0) == (1.0, 1.0)
    h, a = ainews.goal_factors(3, 0)
    assert h < 1.0 and a > 1.0 and abs(h - (1 - 3 * ainews.PER_PLAYER)) < 1e-9
    assert ainews.goal_factors(9, 0) == ainews.goal_factors(4, 0)


def test_learned_weight_starts_at_the_offline_prior_and_follows_the_record(tmp_path):
    from scoresense import stack
    c = db(tmp_path)
    assert stack.model_weight(c)[:2] == (stack.PRIOR_MODEL_WEIGHT, 0)
    good_app = [{"p_h": .9, "p_d": .05, "p_a": .05, "m_h": .4, "m_d": .3, "m_a": .3, "res": 0}] * 40      # the app's own chance was far closer to what happened
    assert stack.fit(good_app)[0] == 1.0
    good_mkt = [{"p_h": .1, "p_d": .1, "p_a": .8, "m_h": .6, "m_d": .2, "m_a": .2, "res": 0}] * 40
    assert stack.fit(good_mkt)[0] == 0.0

"""The 3D match. All 22 men decide for themselves, and still the match ends with exactly the goals and cards it was given and never shows more of anything than the table says.
Runs the match itself in Node, without a picture."""
import json
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest

NODE = shutil.which("node")
REDS = [("red", 0, 6), ("goal", 0, 15), ("corner", 0, 22), ("red", 1, 30), ("goal", 1, 36), ("red", 0, 48), ("save", 0, 53), ("offside", 0, 60), ("card", 1, 66), ("goal", 0, 72), ("wide", 0, 78), ("corner", 1, 84)]
USUAL = [("goal", 0, 23), ("goal", 1, 41), ("goal", 1, 67), ("card", 0, 34), ("card", 1, 71)] + [(k, s, 4 + (i * 17 + s * 9) % 84) for k, many in (("save", 4), ("wide", 8), ("corner", 5), ("offside", 2)) for s in (0, 1) for i in range(many)]
MANY = [("goal", i % 2, 5 + 9 * i) for i in range(9)] + [(k, s, 10 + 7 * i) for k in ("save", "wide") for s in (0, 1) for i in range(6)]
CERTAIN = ("goal", "card", "red")


@pytest.fixture(scope="module")
def played():
    plans = [REDS, [], USUAL, MANY]
    r = subprocess.run([NODE, str(Path(__file__).with_name("sim_match.js")), json.dumps(plans)], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-1500:]
    got = json.loads(r.stdout)
    return list(zip(got["matches"], plans)), got["skipped"]


pytestmark = pytest.mark.skipif(NODE is None, reason="no Node here")


def test_every_match_runs_to_the_end_without_a_fault(played):
    for g, _ in played[0]:
        assert g["bad"] == [] and g["done"] and g["clock"] == 90 and g["halves"] == [45], g
        assert g["seconds"] < 700, g


def test_the_score_and_the_cards_are_exactly_those_it_was_given(played):
    for g, plan in played[0]:
        assert g["score"] == [sum(1 for k, s, _ in plan if k == "goal" and s == side) for side in (0, 1)]
        assert Counter(x for x in g["seen"] if x[:-1] in CERTAIN) == Counter(f"{k}{s}" for k, s, _ in plan if k in CERTAIN)
        assert g["gone"] == [sum(1 for k, s, _ in plan if k == "red" and s == side) for side in (0, 1)]


def test_it_never_shows_more_shots_corners_or_offsides_than_the_table_says(played):
    for g, plan in played[0]:
        table = Counter(f"{k}{s}" for k, s, _ in plan)
        assert all(n <= table[x] for x, n in Counter(g["seen"]).items()), g


def test_most_of_the_match_is_open_play_with_passes(played):
    """The first version was mostly acted scenes: 46 seconds of open play in a match of three minutes."""
    for g, plan in played[0]:
        assert g["open"] > 220 and g["open"] > .5 * g["seconds"] and g["passes"] > 40, g
    shots = [sum(1 for x in g["seen"] if x[:-1] in ("goal", "save", "wide")) for g, _ in played[0]]
    assert shots[2] >= 6 and shots[3] >= 10, shots


def test_skipping_to_full_time_gives_the_same_score_at_once_and_nothing_goes_on(played):
    """The page once said FT on the board and Half time below it, and once a man played on with the ball."""
    want = [sum(1 for k, s, _ in REDS if k == "goal" and s == side) for side in (0, 1)]
    for g in played[1]:
        assert g["late"] == [], g
        assert (g["score"], g["clock"], g["done"], g["half"], g["said"], g["goals"], g["again"], g["open"]) == (want, 90, True, 2, [], sum(want), 0, 0), g

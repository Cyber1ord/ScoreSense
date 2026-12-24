"""The 3D match acts out exactly the events it is given. Runs the match itself in Node, without a picture."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
REDS = [("red", 0, 6), ("goal", 0, 15), ("corner", 0, 22), ("red", 1, 30), ("goal", 1, 36), ("red", 0, 48), ("save", 0, 53), ("offside", 0, 60), ("card", 1, 66), ("goal", 0, 72), ("wide", 0, 78), ("corner", 1, 84)]


@pytest.mark.skipif(NODE is None, reason="no Node here")
def test_the_match_ends_with_the_score_it_was_given_and_a_red_card_leaves_ten_men():
    r = subprocess.run([NODE, str(Path(__file__).with_name("sim_match.js")), json.dumps([REDS, []])], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-1500:]
    for g, plan in zip(json.loads(r.stdout), (REDS, [])):
        assert g["bad"] == [] and g["done"], g
        assert g["score"] == [sum(1 for k, s, _ in plan if k == "goal" and s == side) for side in (0, 1)]
        assert g["seen"] == sorted(k for k, _, _ in plan if k != "wide") and g["gone"] == [sum(1 for k, s, _ in plan if k == "red" and s == side) for side in (0, 1)]      # a shot wide has its own line

"""The ground and the cameras of the 3D match. Follows whole matches in Node, without a picture: nobody stands where he should not, and what matters is always in the picture."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from scoresense import simpage

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="no Node here")


@pytest.fixture(scope="module")
def saw():
    r = subprocess.run([NODE, str(Path(__file__).with_name("sim_view.js"))], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_the_stands_are_full_and_nobody_stands_where_he_should_not(saw):
    g = saw["ground"]
    assert 18000 < g["fans"] < 26000 and g["staff"] > 10
    assert (g["onGrass"], g["floating"], g["staffOut"], g["strays"]) == (0, 0, 0, 0)
    assert 1500 < g["guests"] < g["fans"] / 4                                         # the visitors have one corner


def test_a_goal_makes_only_the_side_that_scored_jump_and_they_calm_down_again(saw):
    assert saw["ground"]["glad"] == [0, 1] and saw["ground"]["calm"] == [0, 0]


def test_a_slower_phone_gets_about_half_the_crowd_and_keeps_it_so(saw):
    g = saw["ground"]
    assert .4 < g["thin"] / g["fans"] < .6 and g["stillThin"] == g["thin"]


def test_the_ground_is_the_same_every_time_whatever_the_dice_of_the_match_say(saw):
    assert saw["ground"]["same"] and not saw["ground"]["old"]


@pytest.mark.parametrize("shape", ["wide", "page", "near"])
def test_every_camera_keeps_what_matters_in_the_picture(saw, shape):
    m = saw[shape]
    assert m["done"] and m["bad"] == [], m["bad"]
    share = {k: seen / n for k, (n, seen) in m["seen"].items()}
    assert share.pop("ball near" if shape == "near" else "ball tv") > .985 and share.pop("ball replay") > .85
    assert min(share.pop("hero face"), share.pop("hero free")) > .8                  # the scorer's face is turned to the camera, and nobody runs through the picture for long
    must, maybe = {"party head", "party feet", "hero head", "hero glad", "others sad", "card men", "card itself"}, {"corner head", "corner feet"}
    assert must <= set(share) <= must | maybe and min(share.values()) > .95, share


def test_a_corner_has_its_own_camera(saw):
    assert any("corner feet" in saw[shape]["seen"] for shape in ("wide", "page", "near"))        # corners come up by themselves, so not every match has one


@pytest.mark.parametrize("shape", ["wide", "page", "near"])
def test_the_flight_over_the_ground_has_no_jump_and_every_match_ends_with_it(saw, shape):
    m = saw[shape]
    assert m["jump"] < 1.5 and 3 < m["landed"] < 4.5                                 # metres from one picture to the next, and seconds until the camera is in its place
    assert m["end"] == [1, 47, 27, 30]                                               # under the roof, the whole ground in the picture


def test_the_pictures_of_the_ground_have_the_size_the_code_counts_on():
    """The code cuts the crowd into 16 men in 12 rows, the standing grass into 8 strips."""
    crowd, grass, tuft = (simpage.asset(n)[1] for n in ("crowd.webp", "grass.webp", "tuft.png"))
    webp = lambda b: (1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")) if b[12:16] == b"VP8X" else tuple(int.from_bytes(b[i:i + 2], "little") & 0x3fff for i in (26, 28))
    assert webp(crowd) == (1024, 1152) and webp(grass) == (512, 512) and (int.from_bytes(tuft[16:20], "big"), int.from_bytes(tuft[20:24], "big")) == (512, 64)


def test_the_match_page_asks_for_nothing_that_is_not_in_the_app():
    js = simpage.asset("page.js")[1].decode("utf-8")
    assert {"crowd.webp", "grass.webp", "tuft.png", "stadium.js", "view.js"} <= set(re.findall(r"'([a-z0-9.]+\.(?:js|bin|webp|png))'", js)) <= set(simpage.FILES)

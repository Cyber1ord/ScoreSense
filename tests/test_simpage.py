"""The Simulator page: pick two teams, see 10,000 matches with My model's numbers, watch one. It changes nothing in the app."""
import http.client
import json
import re

import pytest

from scoresense import lock, simpage, simulator
from scoresense.db import connect
from scoresense.loader import RefreshReport
from tests.test_token import TOKEN, req, serve
from tests.test_web import get, seed, start, wait_ready


@pytest.fixture
def site(tmp_path):
    path = str(tmp_path / "t.db")
    seed(path)
    app, server, port = start(path, refresh_fn=lambda conn: RefreshReport(), on_quit=lambda: None)
    app.start_compute()
    wait_ready(app)
    yield app, port
    server.shutdown()


def data(page, name):
    return json.loads(re.search(f"<script type='application/json' id='{name}'>(.*?)</script>", page, re.S)[1])


def test_it_is_in_the_menu_and_asks_for_two_teams(site):
    _, port = site
    assert "href='/sim'" in get(port, "/")[1]
    status, page, _ = get(port, "/sim")
    assert status == 200 and "Home team" in page and "Away team" in page and "id='ms-data'" not in page
    clubs = data(page, "ms-clubs")
    assert "Strong" in [c[0] for c in clubs["c"]] and all(0 <= c[1] < len(clubs["l"]) for c in clubs["c"])
    assert re.search(r"<option value='home=Strong&amp;away=Weak'[^>]*>[^<]*Strong v Weak", page)                                   # the games on his list, one tap away


def test_a_listed_game_shows_my_models_own_chances(site):
    app, port = site
    row = next(r for r in app.state()[0] if (r["home"], r["away"]) == ("Strong", "Weak"))
    p = lock.result_of(row["breakdown"])
    page = get(port, "/sim?home=Strong&away=Weak")[1]
    big = [int(x) for x in re.findall(r"<b>(\d+)%</b>", page.split("ms-hda")[1])[:3]]
    assert big == [round(x * 100) for x in p] and "10,000 matches" in page and "on your list" in page.lower()
    d = data(page, "ms-data")
    assert (d["h"], d["a"], d["n"]) == ("Strong", "Weak", simulator.N) and len(d["g"]) == simulator.SHOWN and len(d["g"][0]) == 2 * len(d["keys"]) and 0.3 < d["share"] < 0.6
    assert sum(d["seen"].values()) == simulator.N and d["x"] == ["STR", "WEA"] and d["k"][0]["kit"]["shirt"].startswith("#")
    for word in ("Corners", "Yellow cards", "Red cards", "Offsides", "Fouls", "On target", "Over 2.5"):
        assert word in page, word


def test_any_two_teams_play_and_a_slip_of_the_finger_is_helped(site):
    _, port = site
    page = get(port, "/sim?home=mid2&away=STRONG")[1]                                  # capitals do not matter
    assert data(page, "ms-data")["h"] == "Mid2" and "not on your list" in page.lower()
    assert "Pick two different teams" in get(port, "/sim?home=Strong&away=strong")[1]
    miss = get(port, "/sim?home=Stron&away=Weak")[1]
    assert "id='ms-data'" not in miss and "href='/sim?home=Strong&amp;away=Weak'" in miss
    lost = get(port, "/sim?home=Zzyzx+Rovers&away=Weak")[1]
    assert "id='ms-data'" not in lost and "Zzyzx Rovers" in lost and "no past games" in lost.lower()
    assert "id='ms-data'" not in get(port, "/sim?home=Strong")[1]


def test_names_from_outside_cannot_put_code_in_the_page(site):
    app, port = site
    bad = "<img src=x onerror=alert(1)>\"'</script>"
    page = get(port, "/sim?home=%3Cimg+src%3Dx+onerror%3Dalert(1)%3E%22%27%3C%2Fscript%3E&away=Weak")[1]
    assert "<img src=x" not in page
    c = connect(app.db_path)
    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag) SELECT date, league, season, ?, away, hg, ag FROM matches WHERE home='Mid1' LIMIT 20", (bad,))
    c.commit()
    page = get(port, "/sim?home=Strong&away=Weak")[1]
    assert "<img src=x" not in page and bad in [x[0] for x in data(page, "ms-clubs")["c"]]


def test_looking_changes_nothing(site):
    app, _ = site
    c, (rows, day) = connect(app.db_path), app.state()
    was = c.total_changes                                                             # this connection's own writes: the app's start-up check saves its records at the same time
    for q in ({}, {"home": ["Strong"], "away": ["Weak"]}, {"home": ["Mid2"], "away": ["Strong"]}):
        assert "Match <i>simulator</i>" in simpage.body(c, rows, day, q, str)
    assert c.total_changes == was and not c.in_transaction


def raw(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("GET", path)
    r = c.getresponse()
    return r.status, r.read(), dict(r.getheaders())


def test_the_3d_files_come_from_the_app_and_nothing_else_does(site):
    _, port = site
    page = get(port, "/sim?home=Strong&away=Weak")[1]
    for name in simpage.FILES:
        status, body, head = raw(port, "/sim3d/" + name + "?v=1")
        assert status == 200 and len(body) == int(head["Content-Length"]) > 100, name
    assert raw(port, "/sim3d/players.bin")[1][:4] != b"" and raw(port, "/sim3d/page.js")[2]["Content-Type"].startswith("text/javascript")
    for name in ("", "../web.py", "%2e%2e/web.py", "..%2fweb.py", "players.py", "x.js"):
        assert raw(port, "/sim3d/" + name)[0] == 404, name
    js = "".join(simpage.asset(f)[1].decode("utf-8") for f in simpage.FILES if f.endswith(".js") and "three" not in f)
    assert "http://" not in js + page and "https://" not in js                         # works without the internet
    listed = set(re.findall(r"'([a-z0-9.]+\.(?:js|bin|webp|png))'", simpage.asset("page.js")[1].decode("utf-8")))
    assert listed <= set(simpage.FILES) and {"players.bin", "three.min.js", "match.js"} <= listed


def test_an_app_that_came_without_a_3d_file_says_not_found(site, monkeypatch):
    monkeypatch.setattr(simpage, "FILES", (*simpage.FILES, "lost.js"))
    assert simpage.asset("lost.js") is None and raw(site[1], "/sim3d/lost.js")[0] == 404


def test_the_makers_of_the_free_parts_are_named(site):
    page = get(site[1], "/sim?home=Strong&away=Weak")[1]
    for word in ("Microsoft Rocketbox", "Copyright (c) 2020 Microsoft", "mocap.cs.cmu.edu", "NSF EIA-0196217", "three.js", "Permission is hereby granted"):
        assert word in page, word


def test_the_files_need_the_apps_key_like_every_page(tmp_path):
    srv, port = serve(tmp_path, TOKEN)
    try:
        assert req(port, "GET", "/sim3d/page.js")[0] == 403 and req(port, "GET", "/sim")[0] == 403
    finally:
        srv.shutdown()


def test_nicknames_and_slips_of_the_finger_find_the_club():
    have = {"Paris SG", "Juventus", "Juve Stabia", "Inter", "Inter Miami CF", "Arsenal", "Chelsea", "Man United", "Man City"}
    f = lambda t: simpage._find(t, have, {"Paris Saint-Germain": "Paris SG"})
    assert [f(t)[0] for t in ("psg", "Juve", "inter milan", "Man U", "man utd", "paris saint germain")] == ["Paris SG", "Juventus", "Inter", "Man United", "Man United", "Paris SG"]
    assert f("arsnal") == (None, "Arsenal") and f("chealsea") == (None, "Chelsea") and f("spurs")[0] is None and f("qwertyuiop") == (None, None)


def test_the_page_offers_a_club_by_its_nickname_too(site):
    app, port = site
    c = connect(app.db_path)
    c.execute("UPDATE matches SET home='Tottenham' WHERE home='Mid1'"); c.commit()
    assert "spurs" in next(x for x in data(get(port, "/sim")[1], "ms-clubs")["c"] if x[0] == "Tottenham")[2:]


def test_the_match_stays_whole_when_it_scrolls_under_the_search_bar():
    """Chrome cuts a WebGL canvas short by exactly the part a completely solid bar covers (measured on 24 Dec 2026 on a page with nothing else on it). A bar with a rounded corner does not count as solid."""
    assert re.search(r"div\.sbar\{border-radius:[^}]*1px", simpage.asset("page.css")[1].decode("utf-8"))

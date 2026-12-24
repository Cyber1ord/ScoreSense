"""The match simulator: My model's numbers, played 10,000 times. The numbers come first; the 3D match only acts them out."""
import math
import re

import numpy as np
import pytest

from scoresense import lock, mymodel, shipped, simpage, simulator, strips
from scoresense.db import connect, init_schema
from scoresense.fixtures import ask_row, fixture_rows

DAY = "2026-12-01"
SIDES = {"home": 1.6, "away": 1.5, "games": 5000, "until": "2026-11-30", "clubs": {"Fast": [30, 90, 30, 60.0, "c00000", "ffffff", 1.55], "Slow": [30, 15, 60, 41.0, "0000ff", "ffff00", 1.55]}}


@pytest.fixture
def conn(monkeypatch):
    """Two clubs of one league: Fast shoots, wins corners and is booked a lot, Slow does not. Eight more fill the table."""
    c = connect(":memory:")
    init_schema(c)
    rng, clubs = np.random.default_rng(1), ["Fast", "Slow"] + [f"Mid{i}" for i in range(8)]
    pace = {"Fast": 1.5, "Slow": 0.6}
    n = 0
    for lap in range(6):
        for h in clubs:
            for a in clubs:
                if h != a:
                    x, y, day = pace.get(h, 1.0), pace.get(a, 1.0), f"2026-{1 + n * 10 // 540:02d}-{1 + n % 28:02d}"
                    n += 1
                    c.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, shots_h, shots_a, sot_h, sot_a, c_h, c_a, yc_h, yc_a, rc_h, rc_a, f_h, f_a) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              (day, "E0", "2526", h, a, int(rng.poisson(1.5 * x)), int(rng.poisson(1.2 * y)), *(int(rng.poisson(m)) for m in (13 * x, 11 * y, 4.5 * x, 4 * y, 5.5 * x, 4.5 * y, 1.9 * x, 2.1 * y, .1, .1, 11 * x, 12 * y))))
    c.commit()
    monkeypatch.setattr(shipped, "read", lambda name: SIDES if name == simulator.SIDES else {})
    return c


def test_the_table_of_scores_agrees_with_every_chance_it_is_given():
    said = {"Over 2.5 goals": 0.52, "Both teams to score: Yes": 0.55, "Home team to score": 0.80, "Clean sheet nobody asked about": 0.3}
    t = simulator.score_table((1.6, 1.1), (0.48, 0.27, 0.25), said)
    i, j = np.indices(t.shape)
    assert t.sum() == pytest.approx(1) and (t >= 0).all()
    assert [t[i > j].sum(), t[i == j].sum(), t[i < j].sum()] == pytest.approx([0.48, 0.27, 0.25], abs=1e-9)
    assert t[i + j > 2].sum() == pytest.approx(0.52, abs=0.004) and t[(i > 0) & (j > 0)].sum() == pytest.approx(0.55, abs=0.004) and t[i > 0].sum() == pytest.approx(0.80, abs=0.004)
    chance = np.array([[math.exp(-2.7) * 1.6 ** x * 1.1 ** y / math.factorial(x) / math.factorial(y) for y in range(12)] for x in range(12)])
    assert simulator.score_table((1.6, 1.1), [chance[m].sum() for m in (i > j, i == j, i < j)]) == pytest.approx(chance, abs=1e-6)              # nothing to bend: plain chance goals


def test_a_hopeless_pairing_still_gives_a_table():
    t = simulator.score_table((5.2, 0.2), (0.985, 0.012, 0.003), {"Over 2.5 goals": 0.93, "Away team to score": 0.0})
    assert t.sum() == pytest.approx(1) and t.max() < 0.5 and np.isfinite(t).all()


def played(n=20_000, **over):
    av = dict({"shots": (13, 11), "on": (4.6, 3.9), "corners": (5.4, 4.5), "yellow": (1.9, 2.2), "red": (.09, .11), "offsides": (1.7, 1.6), "fouls": (11, 12), "ball": (53, 47)}, **over)
    t = simulator.score_table((1.5, 1.2), (0.44, 0.26, 0.30))
    return t, av, simulator.play(t, av, n, seed=4)


def test_ten_thousand_matches_come_out_as_the_table_says():
    t, av, g = played(10_000)
    h, a = g["goals"].T
    assert [(h > a).mean(), (h == a).mean(), (h < a).mean()] == pytest.approx([0.44, 0.26, 0.30], abs=1.1e-4)      # not 0.44 give or take a point: the page must agree with My model
    assert ((h == 1) & (a == 1)).mean() == pytest.approx(t[1, 1], abs=2e-4)
    assert (h[:5000] > a[:5000]).mean() == pytest.approx(0.44, abs=0.03) and len({tuple(x) for x in g["goals"][:60]}) > 8       # in no order: the first ones shown are a fair sample


def test_every_match_could_have_happened():
    _, _, g = played()
    assert (g["goals"] <= g["on"]).all() and (g["on"] <= g["shots"]).all() and all((g[k] >= 0).all() for k in g)
    assert (g["ball"].sum(1) == 100).all() and g["ball"].min() >= 20 and g["red"].max() <= 2


def test_the_averages_and_the_swings_are_those_of_real_games():
    _, av, g = played(60_000)
    for k in ("corners", "yellow", "red", "offsides", "fouls", "ball"):
        assert g[k].mean(0) == pytest.approx(av[k], rel=0.03), k
    assert g["shots"].mean(0) == pytest.approx(av["shots"], rel=0.03) and g["on"].mean(0) == pytest.approx(av["on"], rel=0.05)
    c = g["corners"]                                                                                  # measured on 13,763 games: spread 1.47 a team, 1.17 both together, -0.20 between the two
    assert c[:, 0].var() / c[:, 0].mean() == pytest.approx(1.47, abs=0.12) and c.sum(1).var() / c.sum(1).mean() == pytest.approx(1.2, abs=0.12)
    assert np.corrcoef(c.T)[0, 1] == pytest.approx(-0.2, abs=0.08) and np.corrcoef(g["shots"][:, 0], c[:, 0])[0, 1] > 0.25
    assert np.corrcoef(g["shots"][:, 0] - g["shots"][:, 1], g["ball"][:, 0])[0, 1] > 0.2                # the side with more of the ball shoots more


def test_the_same_seed_is_the_same_match():
    assert all((played(500)[2][k] == played(500)[2][k]).all() for k in ("goals", "corners", "fouls"))


def test_a_clubs_own_games_show_in_its_numbers(conn):
    av = simulator.averages(conn, "Fast", "Slow", DAY, (2.0, 0.8))
    mid = simulator.averages(conn, "Mid1", "Mid2", DAY, (1.5, 1.2))
    for k in ("shots", "on", "corners", "fouls", "offsides"):
        assert av[k][0] > mid[k][0] and av[k][1] < mid[k][1], k
    assert av["ball"][0] > 55 and sum(av["ball"]) == pytest.approx(100) and mid["ball"][0] == pytest.approx(51.5, abs=2.5)
    assert mid["shots"][0] == pytest.approx(13, rel=0.12) and av["few"] == [] and av["offsides"] == pytest.approx((2.4, 0.8), abs=0.1)


def test_corners_and_cards_are_my_models_when_it_has_them(conn):
    av = simulator.averages(conn, "Fast", "Slow", DAY, (2.0, 0.8), {"corners": (7.0, 3.0), "cards": (2.0, 3.0)})
    assert av["corners"] == (7.0, 3.0)
    assert [av["yellow"][s] + 2 * av["red"][s] for s in (0, 1)] == pytest.approx([2.0, 3.0]) and av["red"][0] == pytest.approx(0.092, abs=0.002)      # that page counts a red card double


def test_clubs_without_numbers_get_the_usual_ones_and_are_named(conn):
    av = simulator.averages(conn, "Never Seen", "Slow", DAY, (1.4, 1.4))
    assert av["few"] == ["Never Seen"] and 9 < av["shots"][0] < 18 and av["offsides"][0] == pytest.approx(1.6, abs=0.7)
    empty = connect(":memory:")
    init_schema(empty)
    av = simulator.averages(empty, "X", "Y", DAY, (1.4, 1.1))
    assert av["few"] == ["X", "Y"] and all(av[k][0] > 0 and av[k][1] > 0 for k in ("shots", "on", "corners", "yellow", "red", "offsides", "fouls"))


def test_only_games_before_the_day_count_and_empty_figures_do_not(conn):
    before = simulator.averages(conn, "Mid1", "Mid2", DAY, (1.4, 1.2))
    ins = "INSERT INTO matches (date, league, season, home, away, hg, ag, shots_h, shots_a, sot_h, sot_a, c_h, c_a, yc_h, yc_a, rc_h, rc_a, f_h, f_a) VALUES (?, 'E0', '2526', 'Mid1', ?, 0, 0, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?)"
    conn.execute(ins, (DAY, "Mid3", 40, 40, 30, 30, 20, 20, 9, 9, 40, 40))                                # the day itself, and
    for k in range(20):
        conn.execute(ins, (f"2026-11-{k + 1:02d}", "Mid4", *[0] * 10))                                       # a source that writes "no data" as nought
    assert simulator.averages(conn, "Mid1", "Mid2", DAY, (1.4, 1.2)) == before


def test_a_club_with_two_spellings_is_one_club(conn):
    clubs, other = simulator.known(conn)
    assert len(clubs) == 10 and other == {}
    conn.execute("INSERT INTO espn_names VALUES ('Fast City', 'Fast'), ('Elsewhere', 'Not Here')")
    conn.execute("INSERT INTO matches (date, league, season, home, away, hg, ag, shots_h, shots_a) SELECT date, 'EX:eng.fa', season, 'Fast City', away, hg, ag, shots_h, shots_a FROM matches WHERE home='Fast' AND date > '2026-06-01'")
    clubs, other = simulator.known(conn)
    assert "Fast City" not in [n for n, _ in clubs] and other == {"Fast City": "Fast"} and dict(clubs)["Fast"] == "E0"
    main, cup = (simulator.averages(conn, t, "Slow", DAY, (2.0, 0.8)) for t in ("Fast", "Fast City"))
    assert main == cup and simulator.kits("Fast City", "Slow", SIDES["clubs"], other)[0]["kit"]["shirt"] == "#c00000"


def test_the_whole_run_agrees_with_my_model_and_saves_nothing(conn):
    row = ask_row(conn, "Fast", "Slow", DAY)
    was = conn.total_changes
    s = simulator.simulate(conn, "Fast", "Slow", DAY, row, seed=2)
    said = {r["label"]: r["p"] for g in row["breakdown"] for r in g["rows"]}
    assert s["p"] == pytest.approx(lock.result_of(row["breakdown"]), abs=2e-4)
    assert s["over25"] == pytest.approx(said["Over 2.5 goals"], abs=0.01) and s["both"] == pytest.approx(said["Both teams to score: Yes"], abs=0.01)
    assert len(s["scores"]) == 5 and [p for _, p in s["scores"]] == sorted((p for _, p in s["scores"]), reverse=True)
    assert s["avg"]["corners"] == pytest.approx(row["means"]["corners"], abs=0.12) and s["span"]["corners"][0] < sum(s["avg"]["corners"]) < s["span"]["corners"][1]
    assert len(s["games"]) == simulator.SHOWN and all(len(g) == len(simulator.COUNTS) * 2 for g in s["games"]) and all(isinstance(v, int) for g in s["games"] for v in g)
    assert sum(s["seen"].values()) == simulator.N and conn.total_changes == was


def test_a_listed_game_and_a_rating_only_game_both_play(conn):
    conn.executemany("INSERT INTO fixtures VALUES (?,?,?,?,?,?,?,?)", [(DAY, "15:00", "E0", "Fast", "Slow", 1.3, 5.0, 9.0), (DAY, "15:00", "SP1", "Madrid", "Sevilla", 1.8, 3.6, 4.5)])
    rows = {r["home"]: r for r in fixture_rows(conn, DAY)}
    for h, a in (("Fast", "Slow"), ("Madrid", "Sevilla")):
        assert simulator.simulate(conn, h, a, DAY, rows[h])["p"] == pytest.approx(lock.result_of(rows[h]["breakdown"]), abs=2e-4)
    assert simulator.simulate(conn, "Nobody", "No one", DAY, ask_row(conn, "Nobody", "No one", DAY)) is None


def test_short_names_tell_the_two_apart():
    f = simulator.codes
    assert f("Arsenal", "Queens Park Rangers") == ("ARS", "QPR") and f("Man United", "Man City") == ("MUN", "MCI") and f("Atlético Madrid", "Real Madrid") == ("AMA", "RMA")
    assert f("AFC Wimbledon", "FC Porto") == ("WIM", "POR") and f("1. FC Köln", "Bayern Munich") == ("KOL", "BMU")
    for pair in (("Real Madrid", "Real Mallorca"), ("Dynamo Kyiv", "Dynamo Kiel"), ("A", "A B"), ("北京", "上海"), ("X", "X")):
        a, b = f(*pair)
        assert a != b and all(1 <= len(x) <= 3 for x in (a, b)), pair


def test_shirts_are_the_clubs_colours_and_never_look_alike():
    k = simulator.kits("Fast", "Slow", SIDES["clubs"])
    assert [x["kit"]["shirt"] for x in k] == ["#c00000", "#0000ff"]
    clubs = {"Red": [0, 0, 0, 0, "d11317", "ffffff"], "Red too": [0, 0, 0, 0, "e20520", "003399"], "All red": [0, 0, 0, 0, "da020e", "dd0010"], "White": [0, 0, 0, 0, "ffffff", "ffffff"], "Black": [0, 0, 0, 0, "000000", ""]}
    for h in [*clubs, "Unknown"]:
        for a in [*clubs, "Unknown 2"]:
            two = simulator.kits(h, a, clubs)
            shirts = [two[0]["kit"]["shirt"], two[1]["kit"]["shirt"], two[0]["keeper"]["shirt"], two[1]["keeper"]["shirt"]]
            assert not simulator.alike(shirts[0], shirts[1]), (h, a, shirts)
            assert min(simulator.far(shirts[2], x) for x in shirts[:2]) > simulator.APART and shirts[2] != shirts[3]      # keepers stand out from both sides
            for x in two:
                assert simulator.far(x["kit"]["ink"], x["kit"]["shirt"]) > 200 and simulator.far(x["kit"]["low"], x["kit"]["shorts"]) > 200 and simulator.far(x["c"], "#080e0c") > 90         # the numbers on the back and on the shorts, and the mark on the dark score line, can be read
    assert simulator.kits("Red", "Red too", clubs)[1]["kit"]["shirt"] == "#003399" and simulator.kits("Unknown", "White", clubs) == simulator.kits("Unknown", "White", clubs)


@pytest.mark.shipped
def test_the_file_with_offsides_and_colours_is_in_the_app():
    d = shipped.read(simulator.SIDES)
    assert d["games"] > 3000 and 1 < d["home"] < 3 and 1 < d["away"] < 3 and len(d["clubs"]) > 600
    for name, (n, own, caught, ball, *two, league) in d["clubs"].items():
        assert n >= 0 and own >= 0 and caught >= 0 and (n == 0 or 20 < ball < 80) and all(len(x) in (0, 6) for x in two) and 0.8 < league < 2.3, name
    assert d["clubs"]["Arsenal"][0] >= 10 and d["clubs"]["Man City"][4] and d["clubs"]["Ath Madrid"][0]            # by the names the app uses


@pytest.mark.shipped
def test_every_pair_of_real_clubs_can_be_told_apart():
    clubs = shipped.read(simulator.SIDES)["clubs"]
    looks = {}
    for name, x in clubs.items():
        looks.setdefault(tuple(f"{int(c[i:i + 2], 16) // 86}" for c in x[4:6] if c for i in (0, 2, 4)), name)          # one club for each family of colours
    assert len(looks) > 40
    for h in looks.values():
        for a in looks.values():
            two = simulator.kits(h, a, clubs)
            shirts, gloves = [x["kit"]["shirt"] for x in two], [x["keeper"]["shirt"] for x in two]
            assert not simulator.alike(*shirts) and gloves[0] != gloves[1], (h, a, shirts, gloves)
            assert min(simulator.far(g, x) for g in gloves for x in shirts) > 170 and all(simulator.far(x["kit"]["ink"], x["kit"]["shirt"]) > 200 for x in two), (h, a, shirts, gloves)


def test_colours_that_could_be_mistaken_for_each_other_from_the_stand():
    for a, b in (("#7a263a", "#e03a3e"), ("#fdb913", "#ff7a00"), ("#17181a", "#1d2136"), ("#ffffff", "#f1e7e0")):           # claret and red, amber and orange, black and navy, white and cream
        assert simulator.alike(a, b) and simulator.alike(b, a), (a, b)
    for a, b in (("#018749", "#103f79"), ("#db0a16", "#0a3a94"), ("#6cabdd", "#ffffff"), ("#111111", "#ffffff")):           # green and blue, red and blue, sky blue and white, black and white
        assert not simulator.alike(a, b) and not simulator.alike(b, a), (a, b)


@pytest.mark.shipped
def test_the_best_known_clubs_wear_their_own_kits():
    clubs = shipped.read(simulator.SIDES)["clubs"]
    wears = lambda h, a: [x["kit"] for x in simulator.kits(h, a, clubs)]
    arsenal, chelsea = wears("Arsenal", "Chelsea")
    assert arsenal["sleeve"] == arsenal["shorts"] == "#ffffff" and arsenal["shirt"] == arsenal["socks"] == "#db0007" and chelsea["shirt"] == chelsea["shorts"] == "#034694"
    assert [k["look"] for k in wears("Milan", "Inter")] == ["stripes", "stripes"]                                         # both have black in the shirt, yet nobody mixes them up
    liverpool, united = wears("Liverpool", "Man United")
    assert liverpool == wears("Liverpool", "Chelsea")[0] and united != wears("Man United", "Chelsea")[0]                    # two red sides: the visitors change
    painted = set(re.findall(r"^    (\w+)\(x, c\) ", simpage.asset("players.js")[1].decode("utf-8"), re.M))
    assert len(painted) >= 8 and len(strips.HOME) > 250
    for name, k in strips.HOME.items():
        assert k["look"] in painted | {None} and (k["look"] is None) == (k["second"] is None) and all(re.fullmatch("#[0-9a-f]{6}", k[x]) for x in ("shirt", "sleeve", "shorts", "socks", "trim")), name


@pytest.mark.shipped
def test_no_two_of_the_best_known_clubs_can_be_mixed_up_and_every_number_can_be_read():
    clubs, names = shipped.read(simulator.SIDES)["clubs"], list(strips.HOME)
    for h in names[::3]:
        for a in names:
            if a == h:
                continue
            two = simulator.kits(h, a, clubs)
            assert not simulator._clash(*(simulator._seen(x["kit"]) for x in two)), (h, a)
            for x in two:
                for k in (x["kit"], x["keeper"]):
                    assert simulator.far(k["ink"], k["shirt"]) > 200 and simulator.far(k["low"], k["shorts"]) > 200, (h, a, k)

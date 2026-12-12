import pytest

from scoresense.db import connect, init_schema
from scoresense import mypicks


@pytest.fixture
def conn(tmp_path):
    c = connect(str(tmp_path / "m.db"))
    init_schema(c)
    c.execute("DELETE FROM my_picks")          # start empty; the real seed is tested separately
    c.execute("DELETE FROM settings WHERE key='mypicks_seeded'")
    c.commit()
    yield c
    c.close()


def pick(c, ticket, market, odds, result, home=None, away="B", pickname="Home", partial=0):
    home = home or "Team%d" % c.execute("SELECT COUNT(*) FROM my_picks").fetchone()[0]    # every pick a different game
    c.execute("INSERT INTO my_picks (ticket,placed,kick,home,away,market,pick,odds,score,result,partial) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
              (ticket, "01/10", "01/10", home, away, market, pickname, odds, "1-0", result, partial))
    c.commit()


def test_family_groups_the_market_names():
    f = mypicks.family
    assert f("Win/Draw/Win") == f("Win with 1UP") == f("Double chance") == f("Double chance 1UP") == "Result (1X2 / double chance)"
    assert f("Team over 0.5") == "Team to score (over 0.5)"
    assert f("Over 1.5") == f("Over 1.5 early goals") == "Over 1.5 goals"
    assert f("Both halves under 1.5") == "Both halves under 1.5: No"
    assert f("Over 3.5") == "Other"


def test_market_stats_hit_rate_vs_odds_implied_and_voids_are_skipped(conn):
    pick(conn, "T1", "Team over 0.5", 1.25, "Won")
    pick(conn, "T1", "Team over 0.5", 1.25, "Won")
    pick(conn, "T1", "Team over 0.5", 1.25, "Lost")
    pick(conn, "T1", "Team over 0.5", 1.25, "Void")
    rows = {r["family"]: r for r in mypicks.market_stats(conn)}
    r = rows["Team to score (over 0.5)"]
    assert r["picks"] == 3 and r["hits"] == 2 and r["rate"] == pytest.approx(2 / 3)
    assert r["implied"] == pytest.approx(0.8)


def test_ticket_results_and_length_table_ignore_partial_tickets(conn):
    for i in range(4):
        pick(conn, "S", "Win/Draw/Win", 1.3, "Won")             # 4 legs, all won
    for i in range(5):
        pick(conn, "L", "Win/Draw/Win", 1.3, "Won" if i else "Lost")   # 5 legs, one lost
    pick(conn, "P", "Win/Draw/Win", 1.3, "Lost", partial=1)     # partial ticket: not counted
    tix = {t["ticket"]: t for t in mypicks.tickets(conn)}
    assert tix["S"]["won"] and tix["S"]["legs"] == 4 and not tix["L"]["won"] and "P" not in tix
    table = {r["label"]: r for r in mypicks.length_table(conn)}
    assert table["1-4 picks"]["tickets"] == 1 and table["1-4 picks"]["won"] == 1
    assert table["5-6 picks"]["tickets"] == 1 and table["5-6 picks"]["won"] == 0
    assert table["5-6 picks"]["leg_rate"] == pytest.approx(0.8)


def test_chance_all_win_uses_the_per_leg_rate():
    assert mypicks.chance_all_win(0.82, 4) == pytest.approx(0.82 ** 4)
    assert mypicks.chance_all_win(0.82, 0) == 1.0


def test_add_slip_parses_lines_and_rejects_bad_ones(conn):
    text = "Chelsea v Arsenal | Win with 1UP | Home | 1.35\nBarca v Real | Team over 0.5 | Barca O0.5 | 1.20\nbroken line"
    n, bad = mypicks.add_slip(conn, "9001", "10/12", text)
    assert n == 2 and bad == ["broken line"]
    rows = conn.execute("SELECT home, away, market, odds, result FROM my_picks WHERE ticket='9001' ORDER BY home").fetchall()
    assert [tuple(r) for r in rows] == [("Barca", "Real", "Team over 0.5", 1.2, "Pending"), ("Chelsea", "Arsenal", "Win with 1UP", 1.35, "Pending")]
    n2, _ = mypicks.add_slip(conn, "9001", "10/12", text)       # same slip twice does not double up
    assert n2 == 0


def test_set_result_accepts_only_known_values(conn):
    mypicks.add_slip(conn, "9002", "10/12", "A v B | Over 1.5 | Over 1.5 | 1.30")
    pid = conn.execute("SELECT rowid FROM my_picks").fetchone()[0]
    assert mypicks.set_result(conn, pid, "Won") and conn.execute("SELECT result FROM my_picks").fetchone()[0] == "Won"
    assert not mypicks.set_result(conn, pid, "Banana")
    assert conn.execute("SELECT result FROM my_picks").fetchone()[0] == "Won"


def test_the_real_slips_are_seeded_once(tmp_path):
    c = connect(str(tmp_path / "s.db"))
    init_schema(c)
    n = c.execute("SELECT COUNT(*) FROM my_picks").fetchone()[0]
    assert n == 255
    c.execute("DELETE FROM my_picks WHERE rowid=(SELECT MIN(rowid) FROM my_picks)")
    c.commit()
    init_schema(c)                      # a second start must not bring the deleted pick back
    assert c.execute("SELECT COUNT(*) FROM my_picks").fetchone()[0] == 254
    full = [t for t in mypicks.tickets(c)]
    assert len(full) >= 35
    c.close()


def test_a_slip_line_may_carry_its_result_so_the_graded_leg_trains_the_model_at_once(conn):
    text = ("A v B | Both teams to score | Yes | 1.40 | Won\nC v D | Win/Draw/Win | Away | 1.32 | 80% | Lost\nE v F | Over 1.5 | Over 1.5 | 1.30\n"
            "G v H | Over 1.5 | Over 1.5 | 1.30 | Maybe\n")
    added, bad = mypicks.add_slip(conn, "T9", "11/12", text)
    assert added == 3 and len(bad) == 1
    got = {r["home"]: (r["result"], r["model_p"]) for r in conn.execute("SELECT home, result, model_p FROM my_picks WHERE ticket='T9'")}
    assert got["A"] == ("Won", None) and got["C"] == ("Lost", 0.8) and got["E"] == ("Pending", None)


def test_latest_slip_legs_are_grouped_by_day_and_kick_off_time_in_collapsible_days():
    from scoresense import modelreport
    from scoresense.db import connect, init_schema
    c = connect(":memory:"); init_schema(c)
    mypicks.add_slip(c, "S1", "12/12",
                     "A v B | Over 1.5 | Over 1.5 | 1.3 | Won | kick 12/12 16:00\nC v D | Over 1.5 | Over 1.5 | 1.3 | Lost | kick 12/12 16:00\n"
                     "E v F | Over 1.5 | Over 1.5 | 1.3 | Won | kick 12/12 20:45\nG v H | Over 1.5 | Over 1.5 | 1.3 | Won | kick 11/12 21:00\n"
                     "I v J | Over 1.5 | Over 1.5 | 1.3 | Won")
    s = modelreport.slips(c)
    assert [l["kick"] for l in s["legs"]] == ["12/12 16:00", "12/12 16:00", "12/12 20:45", "11/12 21:00", "12/12"]
    html = modelreport.render(c, "slips")
    assert html.count("<details") == 2                                               # one per day: 12/12 (4 legs, one without a time) and 11/12
    assert html.index("12/12") < html.index("11/12")                                 # newest day first
    assert "16:00" in html and "20:45" in html and "4 legs" in html
    first = html.index("<details")
    assert "open" in html[first:first + 20] and "open" not in html[html.index("<details", first + 10):][:20]    # the newest day starts open, older days closed


def test_adding_the_same_slip_again_with_times_fills_in_the_missing_kick_off_times():
    from scoresense.db import connect, init_schema
    c = connect(":memory:"); init_schema(c)
    mypicks.add_slip(c, "S1", "12/12", "A v B | Over 1.5 | Over 1.5 | 1.3 | Won")
    n, _ = mypicks.add_slip(c, "S1", "12/12", "A v B | Over 1.5 | Over 1.5 | 1.3 | Won | kick 12/12 16:00")
    assert n == 0 and c.execute("SELECT kick FROM my_picks WHERE ticket='S1'").fetchone()["kick"] == "12/12 16:00"

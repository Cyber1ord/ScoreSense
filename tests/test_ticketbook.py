import pytest
from scoresense import ticketbook
from scoresense.db import connect, init_schema


@pytest.fixture
def conn(tmp_path):
    c = connect(str(tmp_path / "t.db"))
    init_schema(c)
    c.execute("DELETE FROM my_picks")
    c.commit()
    return c


def leg(c, ticket, n, odds, result, partial=0):
    c.execute("INSERT INTO my_picks (ticket,placed,kick,home,away,market,pick,odds,result,partial) VALUES (?,?,?,?,?,?,?,?,?,?)",
              (ticket, "01/12", "01/12", f"H{ticket}{n}", f"A{ticket}{n}", "Win/Draw/Win", "Home", odds, result, partial))


def test_totals_add_up_stake_return_and_profit_only_for_settled_tickets_with_a_stake(conn):
    leg(conn, "W", 1, 2.0, "Won"); leg(conn, "W", 2, 1.5, "Won"); leg(conn, "W", 3, 9.0, "Void")   # wins at 3.0, the void leg drops out
    leg(conn, "L", 1, 2.0, "Won"); leg(conn, "L", 2, 2.0, "Lost")
    leg(conn, "O", 1, 2.0, "Won"); leg(conn, "O", 2, 2.0, "Pending")                              # still open
    leg(conn, "N", 1, 2.0, "Won")                                                                 # won, no stake typed
    leg(conn, "P", 1, 2.0, "Won", partial=1); leg(conn, "my-slip", 1, 2.0, "Won")                 # never counted
    for t, s in (("W", "1000"), ("L", "500"), ("O", "700")):
        assert ticketbook.set_stake(conn, t, s)
    sm = ticketbook.summary(conn)
    assert (sm["tickets"], sm["settled"], sm["open"], sm["won"]) == (4, 3, 1, 2)
    assert sm["staked"] == 1500 and sm["back"] == 3000 and sm["profit"] == 1500 and sm["staked_n"] == 2 and sm["unstaked"] == 1
    assert round(sm["roi"], 2) == 1.0
    assert round(sm["flat"], 2) == round((3.0 - 1) + -1 + (2.0 - 1), 2)


def test_bad_stakes_are_refused_and_empty_or_zero_clears_one(conn):
    leg(conn, "W", 1, 2.0, "Won")
    assert ticketbook.set_stake(conn, "W", "1,500") and ticketbook.tickets(conn)[0]["stake"] == 1500
    for bad in ("abc", "-5", "nan", "inf"):
        assert not ticketbook.set_stake(conn, "W", bad)
    assert ticketbook.tickets(conn)[0]["stake"] == 1500
    assert ticketbook.set_stake(conn, "W", "") and ticketbook.tickets(conn)[0]["stake"] is None


def test_fill_gives_the_same_stake_only_to_tickets_without_one(conn):
    leg(conn, "A", 1, 2.0, "Won"); leg(conn, "B", 1, 2.0, "Lost")
    ticketbook.set_stake(conn, "A", "300")
    assert ticketbook.fill_stake(conn, "100") == 1
    st = {t["ticket"]: t["stake"] for t in ticketbook.tickets(conn)}
    assert st == {"A": 300, "B": 100}
    assert ticketbook.fill_stake(conn, "0") == 0 and ticketbook.fill_stake(conn, "x") == 0

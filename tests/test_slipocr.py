import re
from scoresense import slipocr

SEPARATE = """My Bets
Open
26/09 14:00
Benfica
Famalicao
Win with 1UP
Home
1.03
Bournemouth
Wolves
Over 1.5
Over 1.5
1,12
Total Odds 1.15
"""

ONE_LINE = """Real Sociedad v Torreense
Win with 1UP
Home
1.04
Leicester - Preston
Team over 0.5
Leicester O0.5
1.08
"""


def test_teams_on_separate_lines_before_the_market():
    lines, bad = slipocr.parse(SEPARATE)
    assert lines == "Benfica v Famalicao | Win with 1UP | Home | 1.03\nBournemouth v Wolves | Over 1.5 | Over 1.5 | 1.12"


def test_teams_on_one_line_with_v_or_dash():
    lines, _ = slipocr.parse(ONE_LINE)
    assert lines.splitlines() == ["Real Sociedad v Torreense | Win with 1UP | Home | 1.04", "Leicester v Preston | Team over 0.5 | Leicester O0.5 | 1.08"]


def _nokick(text):
    return re.sub(r" \| kick \d+/\d+ \d+:\d+", "", text)


def test_the_output_is_accepted_by_the_slip_parser():
    from scoresense import mypicks
    legs, bad = mypicks.parse_lines(slipocr.parse(SEPARATE)[0])
    assert len(legs) == 2 and not bad


def test_noise_and_unknown_markets_give_nothing_rather_than_guesses():
    assert slipocr.parse("Total Odds 2.68\nStake 1,000\nPotential Win 2,675")[0] == ""
    assert slipocr.parse("")[0] == ""
    assert slipocr.parse("A\nB\nCorners over 9.5\nOver\n1.8")[0] == ""      # a market the app has no chance for is left out


def test_a_market_with_no_price_is_reported_not_made_up():
    lines, bad = slipocr.parse("Benfica\nFamalicao\nWin with 1UP\nHome\n")
    assert lines == "" and bad and "Win with 1UP" in bad[0]


# What a text reader finds on SportyBet's "Ticket Details" page (taken from a real screenshot; two team lines were garbled by the reader)
TICKET = """Ticket ID: 626899 10/12 20:55
Multiple Won
Total Stake 1,000.00
Game ID: 46544 | 10/12 20:00
MC Alger vs ES Setif
FT Score 1:1 | Match Tracker
Pick Over 0.5 @1.37
Market MC Alger Over/Under
Outcome Over 0.5
Game ID: 29159 | 10/12 21:00
Benfica vs OFI Crete
FT Score 6:1 | Match Tracker
Pick Home @1.03
Market 1X2 - 1UP
Outcome Home
1UP achieved! Enjoy your early success!
Game ID: 28207 | 10/12 21:00
Bayer Leverkusen vs Besiktas Istanbul
FT Score 4:0 | Match Tracker
Pick Home @1.19
Market 1X2- 1UP
Outcome Home
Game ID: 28920 | 10/12 21:00
PEC i Sofi A SI
FT Score 3:3 | Match Tracker
Pick Home or Draw @1.14
Market Double Chance - 1UP
Outcome Home or Draw
Game ID: 45398 | 10/12 21:00
Leicester vs Sheffield Wednesday
FT Score 2:0 | Match Tracker
Pick Over 0.5 @1.08
Market Leicester Over/Under
Outcome Over 0.5
"""


def test_reads_the_real_ticket_details_page():
    lines, bad = slipocr.parse(TICKET)
    assert _nokick(lines).splitlines() == [
        "MC Alger v ES Setif | Team over 0.5 | MC Alger O0.5 | 1.37 | Won",
        "Benfica v OFI Crete | Win with 1UP | Home | 1.03 | Won",
        "Bayer Leverkusen v Besiktas Istanbul | Win with 1UP | Home | 1.19 | Won",
        "Leicester v Sheffield Wednesday | Team over 0.5 | Leicester O0.5 | 1.08 | Won"]
    assert len(bad) == 1 and "teams" in bad[0]          # the garbled one is reported, not guessed


def test_reads_the_ticket_when_the_reader_lists_labels_and_values_in_separate_blocks():
    text = ("Game ID: 29159 | 10/12 21:00\nBenfica vs OFI Crete\nFT Score 6:1\nPick\nMarket\nOutcome\nHome @1.03\n1X2 - 1UP\nHome\n"
            "Game ID: 28920 | 10/12 21:00\nLevski Sofia vs Lillestrom SK\nPick\nMarket\nOutcome\nHome or Draw @1,14\nDouble Chance - 1UP\nHome or Draw\n")
    lines, bad = slipocr.parse(text)
    assert _nokick(lines).splitlines() == ["Benfica v OFI Crete | Win with 1UP | Home | 1.03 | Won",
                                  "Levski Sofia v Lillestrom SK | Double chance 1UP | Home or Draw | 1.14 | Won"]   # labels apart from values: the last plain value is the Outcome, equal to the Pick = won
    assert not bad


def test_plain_markets_and_totals_on_the_ticket_page():
    text = ("Game ID: 1\nA vs B\nPick Home or Away @1.20\nMarket Double Chance\nOutcome Home or Away\n"
            "Game ID: 2\nC vs D\nPick Over 1.5 @1.30\nMarket Over/Under\nOutcome Over 1.5\n"
            "Game ID: 3\nE vs F\nPick Over 1.5 @1.40\nMarket E Over/Under\nOutcome Over 1.5\n"
            "Game ID: 4\nG vs H\nPick Something @1.40\nMarket Corners Handicap\nOutcome x\n")
    lines, bad = slipocr.parse(text)
    assert lines.splitlines() == ["A v B | Double chance | Home or Away | 1.20 | Won", "C v D | Over 1.5 | Over 1.5 | 1.30 | Won",
                                  "E v F | Team over 1.5 | E Over 1.5 | 1.40 | Won"]
    assert len(bad) == 1 and "Corners Handicap" in bad[0]


def test_ticket_reader_copes_with_a_phone_reader_that_garbles_symbols_and_drops_game_id_lines():
    text = ("Ticket ID: 626899 10/12 20:55\nTotal Odds 2.64\n"
            "MC Alger vs ES Setif\nFT Score 1:1 | Match Tracker\n© Pick Over 0.5 ©1.37 ✓\nMarket MC Alger Over/Under\nOutcome Over 0.5\n"
            "Benfica vs OFI Crete\nFT Score 6:1\nPick Home 1.03 ✓\nMarket 1X2 - 1UP\nOutcome Home\n1UP achieved! Enjoy your early success!\n"
            "Levski Sofia Vs Lillestrom SK\nPick Home or Draw @1.14\nMarket Double Chance - 1UP\nOutcome Home or Draw\n")
    lines, bad = slipocr.parse(text)
    assert lines.splitlines() == ["MC Alger v ES Setif | Team over 0.5 | MC Alger O0.5 | 1.37 | Won",
                                  "Benfica v OFI Crete | Win with 1UP | Home | 1.03 | Won",
                                  "Levski Sofia v Lillestrom SK | Double chance 1UP | Home or Draw | 1.14 | Won"]
    assert not bad


def test_the_real_tesseract_reading_of_the_whole_ticket_page_gives_six_of_seven_legs():
    from pathlib import Path
    lines, bad = slipocr.parse((Path(__file__).parent / "data" / "ticket_ocr.txt").read_text())
    got = _nokick(lines).splitlines()
    assert len(got) == 6 and "MC Alger v ES Setif | Team over 0.5 | MC Alger O0.5 | 1.37 | Won" in got
    assert "Leicester v Sheffield Wednesday | Team over 0.5 | Leicester O0.5 | 1.08 | Won" in got
    assert len(bad) == 1


OPEN_BETS = """How to Cashout?
Open Bets (1)
Multiple
© © Over 0.5 @1.21 Macarthur FC Over/Under
Adelaide United FC vs M hur FC
11/12 09:40
© © Over 0.5 @1.32 Perth Glory FC Over/Under
Perth Glory FC vs Melbourne City FC
11/12 11:45
© Home @1.19 1X2
Inter vs Torino
Stake 2,675.00
Pot. Win 4,349.42
Cashout NGN 2,675.00"""


def test_open_bets_card_is_read_leg_by_leg_and_a_dropped_team_name_is_repaired():
    from scoresense import slipocr
    text, bad = slipocr.parse(OPEN_BETS)
    assert text.splitlines() == [
        "Adelaide United FC v Macarthur FC | Team over 0.5 | Macarthur FC O0.5 | 1.21",
        "Perth Glory FC v Melbourne City FC | Team over 0.5 | Perth Glory FC O0.5 | 1.32",
        "Inter v Torino | Win/Draw/Win | Home | 1.19"] and bad == []


SCRAMBLED = """36
All
How to Cashout?
Multiple
Stake
Pot. Win
Open Bets (1)
11/12 09:40
Adelaide United FC Vs Macarthur FC
Over 0.5 @1.21 Macarthur FC Over/Under
11/12 11:45
Bet History
Perth Glory FC vs Melbourne City FC
AZ Menu
Over 0.5 @1.32 Perth Glory FC Over/Under"""


def test_open_bets_text_in_scrambled_order_still_gives_every_match():
    from scoresense import slipocr
    text, bad = slipocr.parse(SCRAMBLED)
    assert text.splitlines() == [
        "Adelaide United FC v Macarthur FC | Team over 0.5 | Macarthur FC O0.5 | 1.21",
        "Perth Glory FC v Melbourne City FC | Team over 0.5 | Perth Glory FC O0.5 | 1.32"] and bad == []
    many = "\n".join(f"Team{n} FC vs Other{n} FC\nHome @1.{10 + n} 1X2" for n in range(1, 9))
    assert len(slipocr.parse(many)[0].splitlines()) == 8
    assert len(slipocr.parse("Aston Villa vs Leeds\nHome @1.30 1X2")[0].splitlines()) == 1


def test_the_twelve_leg_open_bet_screenshot_reads_every_new_market():
    from pathlib import Path
    lines, bad = slipocr.parse((Path(__file__).parent / "data" / "openbets12_ocr.txt").read_text())
    got = [l.split(" | ")[1:] for l in lines.splitlines()]      # team names come out garbled on this desktop OCR; the markets and prices must not
    assert not bad and len(got) >= 8
    assert ["Both halves under 1.5", "No", "1.24"] in got and ["Over 2.5 early goals", "Over 2.5 early goals", "1.43"] in got
    assert ["Home win either half", "Yes", "1.44"] in got and ["Match over 0.5", "Over 0.5", "1.10"] in got


def test_other_new_markets_are_read_from_the_pick_and_market_lines():
    text = ("Open Bets (4)\nMultiple\nYes @1.80 GG/NG\nAlpha FC vs Beta FC\nHome @1.30 Draw No Bet\nGamma vs Delta\n"
            "Over 0.5 @1.25 1st Half - Over/Under\nEpsilon vs Zeta\nUnder 3.5 @1.20 Over/Under\nEta vs Theta\n")
    lines, bad = slipocr.parse(text)
    got = {l.split(" | ")[1] + "|" + l.split(" | ")[2] for l in lines.splitlines()}
    assert not bad and got == {"Both teams to score|Yes", "Draw no bet|Home", "First half over 0.5|Over 0.5", "Under 3.5|Under 3.5"}


TICKET12 = """Game ID: 23585 | 11/12 20:45
Udinese vs Frosinone
FT Score 2:3 | Match Tracker
Pick Over 2.5 @1.56 ✓
Over/Under - Early Goals
Outcome Over 2.5
EarlyGoals achieved! Enjoy your early success!
Game ID: 41296 | 11/12 18:30
1. FC Magdeburg vs 1 FC Nuremberg
FT Score 1:1
Pick Over 2.5 @1.43
Market Over/Under - Early Goals
Outcome Under 2.5
Game ID: 29696 | 11/12 20:30
Legia Warszawa vs Pogon Szczecin
FT Score 1:1
Pick No @1.57
Both Halves Under 1.5
Outcome Yes
Game ID: 29599 | 11/12 20:45
Bangor FC vs Linfield FC
Pick Away @1.32
Market 1X2
Outcome Draw
Game ID: 25873 | 11/12 23:30
Club Aurora vs Blooming Santa Cruz
Pick Home @1.12 ✓
Market 1X2 - 1UP
Outcome Home
1UP achieved! Enjoy your early success!
Game ID: 42452 | 11/12 21:00
Elche CF vs Sevilla
FT Score 0:0
Pick Over 0.5 @1.48
Market Elche CEF Over/Under
Outcome Under 0.5
Game ID: 30600 | 11/12 23:30
The Strongest vs Guabira Montero
Pick Yes @1.40 ✓
Market GG/NG
Outcome Yes
"""


def test_ticket_details_page_reads_the_pick_from_the_pick_line_and_the_result_from_the_outcome():
    lines, bad = slipocr.parse(TICKET12)
    got = _nokick(lines).splitlines()
    assert not bad and len(got) == 7
    assert "Udinese v Frosinone | Over 2.5 early goals | Over 2.5 early goals | 1.56 | Won" in got      # market line dropped by the reader; early-win banner
    assert "1. FC Magdeburg v 1 FC Nuremberg | Over 2.5 early goals | Over 2.5 early goals | 1.43 | Lost" in got   # lost leg keeps ITS pick, not the outcome
    assert "Legia Warszawa v Pogon Szczecin | Both halves under 1.5 | No | 1.57 | Lost" in got
    assert "Bangor FC v Linfield FC | Win/Draw/Win | Away | 1.32 | Lost" in got
    assert "Club Aurora v Blooming Santa Cruz | Win with 1UP | Home | 1.12 | Won" in got
    assert "Elche CF v Sevilla | Team over 0.5 | Elche CF O0.5 | 1.48 | Lost" in got                    # "Elche CEF" snapped to the real team
    assert "The Strongest v Guabira Montero | Both teams to score | Yes | 1.40 | Won" in got


BOOKINGS = """Game ID: 13772 | 12/12 20:45
Como 1907 vs Bologna
FT Score 2:1 | Match Tracker
Pick Over 1.5 @1.22
Market Over/Under - Early Goals
Outcome Over 1.5
Game ID: 35884 | 12/12 20:45
Le Havre vs Le Mans FC
FT Score 2:0 | Match Tracker
Pick Over 2.5 @1.17
Market Bookings - Over/Under
Outcome Over 2.5
Game ID: 11111 | 12/12 21:00
Lyon vs Nantes
FT Score 1:0 | Match Tracker
Pick Under 8.5 @1.40
Market Corners - Over/Under
Outcome Over 8.5
"""


def test_bookings_and_corners_over_under_are_read_with_their_kick_off_time():
    lines, bad = slipocr.parse(BOOKINGS)
    got = lines.splitlines()
    assert not bad
    assert "Le Havre v Le Mans FC | Bookings over 2.5 | Over 2.5 | 1.17 | Won | kick 12/12 20:45" in got
    assert "Lyon v Nantes | Corners under 8.5 | Under 8.5 | 1.40 | Lost | kick 12/12 21:00" in got
    assert any(l.startswith("Como 1907 v Bologna | Over 1.5 early goals") and l.endswith("kick 12/12 20:45") for l in got)


def test_kick_off_time_on_a_line_is_stored_and_a_bookings_leg_is_accepted():
    from scoresense import mypicks
    from scoresense.db import connect, init_schema
    c = connect(":memory:"); init_schema(c)
    n, bad = mypicks.add_slip(c, "T1", "12/12", "Le Havre v Le Mans FC | Bookings over 2.5 | Over 2.5 | 1.17 | Won | kick 12/12 20:45")
    assert n == 1 and not bad
    r = c.execute("SELECT kick, market, result FROM my_picks WHERE ticket='T1'").fetchone()
    assert (r["kick"], r["market"], r["result"]) == ("12/12 20:45", "Bookings over 2.5", "Won")
    n, bad = mypicks.add_slip(c, "T2", "12/12", "A v B | Over 1.5 | Over 1.5 | 1.30")
    assert c.execute("SELECT kick FROM my_picks WHERE ticket='T2'").fetchone()["kick"] == "12/12"        # no time given: as before


TEN_LEGS = [
    ("Game ID: 13439 | 12/12 16:00", "Liverpool vs Leeds United", "FT Score 0:0 | Match Tracker", "Over 0.5 @1.50", "Liverpool Over/Under", "Under 0.5"),
    ("Game ID: 27464 | 12/12 18:30", "Man City vs Chelsea", "FT Score 3:3 | Match Tracker", "Home or Away @1.24", "Double Chance", None),
    ("Game ID: 13772 | 12/12 20:45", "Como 1907 vs Bologna", "FT Score 2:1 | Match Tracker", "Over 1.5 @1.22 ✓", "Over/Under - Early Goals", "Over 1.5"),
    ("Game ID: 35717 | 12/12 17:00", "Al Nassr Club vs Al-Shabab FC (SA)", "FT Score 2:1 | Match Tracker", "Home @1.27 ✓", "1X2 - 1UP", "Home"),
]


def _ticket(separate):
    out = []
    for gid, teams, ft, pick, market, outcome in TEN_LEGS:
        out += [gid, teams, ft]
        if separate:
            out += ["Pick", "Market"] + (["Outcome"] if outcome else []) + [pick, market] + ([outcome] if outcome else [])
        else:
            out += [f"Pick {pick}", f"Market {market}"] + ([f"Outcome {outcome}"] if outcome else [])
    return "\n".join(out)


def test_ticket_result_is_outcome_against_pick_whatever_the_layout_and_the_score_settles_a_missing_outcome():
    for separate in (False, True):
        lines, bad = slipocr.parse(_ticket(separate))
        rows = {l.split(" | ")[0]: l.split(" | ") for l in lines.splitlines()}
        assert not bad
        assert rows["Liverpool v Leeds United"][4] == "Lost"                       # pick Over 0.5, outcome Under 0.5
        assert rows["Como 1907 v Bologna"][4] == "Won"                              # outcome equals pick
        assert rows["Man City v Chelsea"][4] == "Lost"                              # no Outcome line: 3-3 is not a Home or Away result
        assert rows["Al Nassr Club v Al-Shabab FC (SA)"][4] == "Won"


def test_a_lost_or_garbled_market_line_is_worked_out_from_the_rest_of_the_leg():
    text = ("Game ID: 13439 | 12/12 16:00\nLiverpool vs Leeds United\nFT Score 0:0 | Match Tracker\nPick Over 0.5 @1.50\nOutcome Under 0.5\nLiverpool Over/Under\n"
            "Game ID: 35717 | 12/12 17:00\nAl Nassr Club vs Al-Shabab FC (SA)\nFT Score 2:1 | Match Tracker\nPick Home @1.27 ✓\nMarket 1v\nOutcome Home\n1UP achieved! Enjoy your early success!\n"
            "Game ID: 35696 | 12/12 17:15\nPSG vs Paris FC\nFT Score 2:0 | Match Tracker\nPick Home @1.66 ✓\nMarket 1x\nOutcome Home\n")
    lines, bad = slipocr.parse(text)
    rows = {l.split(" | ")[0]: l.split(" | ") for l in lines.splitlines()}
    assert not bad
    assert rows["Liverpool v Leeds United"][1:5] == ["Team over 0.5", "Liverpool O0.5", "1.50", "Lost"]
    assert rows["Al Nassr Club v Al-Shabab FC (SA)"][1] == "Win with 1UP" and rows["Al Nassr Club v Al-Shabab FC (SA)"][4] == "Won"
    assert rows["PSG v Paris FC"][1] == "Win/Draw/Win"


def test_ticket_leg_whose_teams_are_split_over_lines_is_still_read():
    tail = "Pick Home @1.59\nMarket 1X2 - 1UP\nOutcome Away\n"
    game = "Game ID: 45917 | 13/12 23:00\n"
    want = "Alianza Lima v Universitario de Deportes | Win with 1UP | Home | 1.59 | Lost | kick 13/12 23:00"
    for teams in ("Alianza Lima vs\nUniversitario de Deportes\n", "Alianza Lima\nvs Universitario de Deportes\n",
                  "Alianza Lima\nvs\nUniversitario de Deportes\n"):
        out, bad = slipocr.parse_ticket(game + teams + tail)
        assert out == want and not bad
    out, bad = slipocr.parse_ticket(game + "Alianza Lima Universitario de Deportes\n" + tail)
    assert out == "" and "Home @1.59" in bad[0]          # unreadable teams: the message now names the leg

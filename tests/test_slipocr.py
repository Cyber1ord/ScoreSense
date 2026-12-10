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

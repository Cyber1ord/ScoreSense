from scoresense import divisions as dv


def test_tiers_come_from_the_league_code():
    assert dv.tier("E0") == 1 and dv.tier("E3") == 4 and dv.tier("SC1") == 2
    assert dv.tier("EX:ned.2") == 2 and dv.tier("EX:nor.1") == 1 and dv.tier("EX:usa.usl.1") == 2 and dv.tier("EX:usa.usl.l1") == 3
    assert dv.tier("EX:ned.cup") is None and dv.tier("EX:eng.fa") is None and dv.tier("OA:UEFA Champions League") is None
    assert dv.is_cup("EX:ned.cup") and not dv.is_cup("EX:ned.2") and dv.is_domestic("N1")


def test_a_cup_tie_says_what_kind_it_is():
    assert dv.label(("E0", "E3")) == "Cross-division · tier 1 v tier 4" and "one league" in dv.label(("E0", "E0")) and "earlier cup prices" in dv.label(("E3", None))


def test_comparison_bar_shows_my_model_as_the_blend_and_the_app_model_apart():
    from scoresense import agree
    r = {"m_h": .90, "m_d": .07, "m_a": .03, "markets": {"h": .2, "d": .24, "a": .56}, "blend": (.90, .07, .03), "viti": None}
    j = agree.football(r)
    assert j["favs"]["My model"][0] == "h" and j["favs"]["App model"][0] == "a" and j["favs"]["Market"][0] == "h"
    same = agree.football({**r, "markets": {"h": .9, "d": .07, "a": .03}})
    assert "App model" not in same["favs"]

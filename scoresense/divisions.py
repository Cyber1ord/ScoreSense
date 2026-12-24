"""Which division a league is, and which competitions are cups: ties between clubs of different leagues, forecast by cupline.py."""
import re

CUP_SLUGS = {"afc.champions", "afc.cup", "arg.copa", "bra.copa_do_brazil", "caf.champions", "caf.confed", "conmebol.libertadores", "conmebol.sudamericana",
             "eng.fa", "eng.league_cup", "eng.trophy", "esp.copa_del_rey", "fra.coupe_de_france", "ger.dfb_pokal", "ita.coppa_italia", "ned.cup",
             "por.taca.portugal", "sco.challenge", "sco.cis", "uefa.champions", "uefa.europa", "uefa.europa.conf", "uefa.nations", "club.friendly", "fifa.friendly"}
FD_TIERS = {"E0": 1, "E1": 2, "E2": 3, "E3": 4, "EC": 5, "SC0": 1, "SC1": 2, "SC2": 3, "SC3": 4, "D1": 1, "D2": 2, "I1": 1, "I2": 2, "SP1": 1, "SP2": 2,
            "F1": 1, "F2": 2, "N1": 1, "B1": 1, "P1": 1, "T1": 1, "G1": 1}
CUPS = "Cups"            # all cups together: one line in the Model test and one share in the Learned blend, because a single cup has too few games to prove anything


def tier(code):
    """The tier of a division (1 = top flight), or None when the code is not a division (a cup, or something unknown)."""
    code = str(code or "")
    if code in FD_TIERS:
        return FD_TIERS[code]
    if not code.startswith("EX:"):
        return None
    slug = code[3:]
    if slug in CUP_SLUGS:
        return None
    if slug == "usa.usl.1":
        return 2
    if slug == "usa.usl.l1":
        return 3
    m = re.fullmatch(r"[a-z]+\.(\d)", slug)
    return int(m.group(1)) if m else None


def is_domestic(code):
    return tier(code) is not None


def is_cup(code):
    code = str(code or "")
    return code.startswith("EX:") and code[3:] in CUP_SLUGS


def label(leagues):
    """The words on the card of a cup tie. leagues: each side's own league, None for a side from outside the leagues with prices."""
    if None in leagues:
        return "Cup tie judged on earlier cup prices"
    if leagues[0] == leagues[1]:
        return "Cup tie inside one league"
    return f"Cross-division · tier {tier(leagues[0])} v tier {tier(leagues[1])}"

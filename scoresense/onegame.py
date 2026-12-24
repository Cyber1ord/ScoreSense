"""One real game, one line in the list. The feeds all list the same games, each in its own words: ESPN writes "Union St.-Gilloise", football-data "St. Gilloise", the odds feeds that, "Union SG" and
"Union Saint-Gilloise". They have names of their own for the cups too, and now and then the two sides the wrong way round. ESPN changes its mind as well: a club gets its real name, a "TBD" its
opponent, television another day. Here every line finds the game it stands for. The one that stays is the one the results come in under: ESPN's in its competitions, football-data's in the others."""
import re
from collections import defaultdict
from datetime import date, timedelta

from scoresense import names
from scoresense.divisions import is_cup
from scoresense.loader import _clean

FRIENDLY = ("EX:club.friendly", "EX:fifa.friendly")                                     # only here can a club play twice on one day
CUP = re.compile(r"cup|copa|coppa|coupe|pokal|taca|shield|troph", re.I)          # an odds feed's name for something that is no league, even between two clubs of one league
KEYS = {   # an odds feed's name for a competition -> ours
    "uefa_champs_league": "EX:uefa.champions", "uefa_champions_league": "EX:uefa.champions", "uefa_europa_league": "EX:uefa.europa", "uefa_conference_league": "EX:uefa.europa.conf",
    "uefa_europa_conference_league": "EX:uefa.europa.conf", "uefa_nations_league": "EX:uefa.nations", "copa_libertadores": "EX:conmebol.libertadores", "conmebol_copa_libertadores": "EX:conmebol.libertadores",
    "copa_sudamericana": "EX:conmebol.sudamericana", "conmebol_copa_sudamericana": "EX:conmebol.sudamericana",
    "fa_cup": "EX:eng.fa", "england_fa_cup": "EX:eng.fa", "efl_cup": "EX:eng.league_cup", "england_efl_cup": "EX:eng.league_cup", "carabao_cup": "EX:eng.league_cup", "efl_trophy": "EX:eng.trophy",
    "copa_del_rey": "EX:esp.copa_del_rey", "spain_copa_del_rey": "EX:esp.copa_del_rey", "coppa_italia": "EX:ita.coppa_italia", "italy_coppa_italia": "EX:ita.coppa_italia",
    "dfb_pokal": "EX:ger.dfb_pokal", "germany_dfb_pokal": "EX:ger.dfb_pokal", "coupe_de_france": "EX:fra.coupe_de_france", "france_coupe_de_france": "EX:fra.coupe_de_france",
    "england_league1": "E2", "england_league2": "E3", "greek_super_league": "G1", "turkey_super_lig": "T1", "netherlands_eerste_divisie": "EX:ned.2", "swiss_super_league": "EX:sui.1",
    "switzerland_superleague": "EX:sui.1", "austria_bundesliga": "EX:aut.1", "eliteserien": "EX:nor.1", "norway_eliteserien": "EX:nor.1", "allsvenskan": "EX:swe.1", "sweden_allsvenskan": "EX:swe.1",
    "denmark_superliga": "EX:den.1", "liga_mx": "EX:mex.1", "mexico_ligamx": "EX:mex.1", "mls": "EX:usa.1", "usa_mls": "EX:usa.1", "brazil_campeonato": "EX:bra.1", "argentina_primera": "EX:arg.1",
    "argentina_primera_division": "EX:arg.1", "japan_j_league": "EX:jpn.1", "saudi_arabia_pro_league": "EX:ksa.1", "poland_ekstraklasa": "EX:pol.1"}
OWN = {"OA:" + k.replace("_", " ").title(): v for k, v in KEYS.items()} | {"OA:UEFA Champions League": "EX:uefa.champions", "OA:UEFA Europa League": "EX:uefa.europa"}


def in_our_names(league):
    """Do football-data's clubs play in this competition of an odds feed? Only then may its long names be cut down to theirs: Inter Miami is no Inter, Liverpool of Montevideo no Liverpool."""
    code = OWN.get(league, league)
    return not code.startswith("EX:") or is_cup(code) and code[3:].split(".")[0] in ("uefa", "eng", "sco", "esp", "ger", "ita", "fra", "por", "ned")


def coming(conn, today, league="%"):
    return [dict(r) for r in conn.execute("SELECT rowid AS id, date, time, league, home, away, odds_h, odds_d, odds_a FROM fixtures WHERE date>=? AND league LIKE ? ORDER BY rowid", (today, league))]


class Clubs:
    """Which club a feed means by a name."""

    def __init__(self, conn):
        self.fix, self.ours = (dict(tuple(r) for r in conn.execute(q)) for q in ("SELECT alias, canonical FROM aliases", "SELECT theirs, ours FROM espn_names"))
        self.seen = {}
        self.known = {self.of(r[0])[0] for r in conn.execute("SELECT home FROM matches UNION SELECT away FROM matches")} - {""}

    def of(self, name):
        """(one spelling for the club, which of its teams, the words that tell it from others)"""
        if name not in self.seen:
            n = self.fix.get(name, name)
            n = self.ours.get(n, n)
            self.seen[name] = _clean(n), names.which_team(n), frozenset(names._core(n).split())
        return self.seen[name]

    def knows(self, name):
        return self.of(name)[0] in self.known

    def fits(self, a, b, sure=True):
        """2: the same club. 1: it may be, every word of one name is in the other. 0: no telling. -1: two clubs the app knows apart (Man City and Man United share a word, no more)."""
        x, y = self.of(a), self.of(b)
        if x[0] and x[0] == y[0]:
            return 2
        if sure and x[0] in self.known and y[0] in self.known:
            return -1
        return int(x[1] == y[1] and bool(x[2] and y[2]) and (x[2] <= y[2] or y[2] <= x[2]))


class Listed:
    """Lines of the list, to find the game another line stands for."""

    def __init__(self, conn, rows, clubs=None):
        self.clubs, self.days, self.pairs = clubs or Clubs(conn), defaultdict(list), defaultdict(list)
        for f in rows:
            self.add(f)

    def add(self, f):
        self.days[f["date"]].append(f)
        self.pairs[OWN.get(f["league"], f["league"]), self.clubs.of(f["home"])[0], self.clubs.of(f["away"])[0]].append(f)

    def find(self, r, least=1, sure=True):
        """(the game r stands for, 1, or -1 where r has the two sides the wrong way round), or (None, 0). 4: both clubs are the same. 3: one is, the other may be. 2: one is, in a competition where a
        club plays once a day. 1: both may be, in the same competition or at the same hour."""
        code, day, best = OWN.get(r["league"], r["league"]), date.fromisoformat(r["date"]), (least - 1, None, 0)
        for off in (0, -1, 1):                                                                     # feeds can differ by a day around midnight
            for x in self.days.get((day + timedelta(off)).isoformat(), ()):
                same, hour = OWN.get(x["league"], x["league"]) == code, bool(r["time"]) and r["time"] == x["time"]
                for way, h, a in ((1, x["home"], x["away"]), (-1, x["away"], x["home"])):
                    one, two = self.clubs.fits(r["home"], h, sure), self.clubs.fits(r["away"], a, sure)
                    if min(one, two) < 0 or one + two < 2:
                        continue
                    s = 4 if one + two == 4 else 3 if one + two == 3 else 2 if max(one, two) == 2 else 1
                    if s < 3 and (off or not (same and (code not in FRIENDLY or hour) if s == 2 else same or hour)):
                        continue
                    if s > best[0]:
                        best = s, x, way
            if best[0] == 4:
                break
        return best[1:]

    def elsewhere(self, r, days=21):
        """The same game in the same competition on another day: it has been moved."""
        day = date.fromisoformat(r["date"])
        far = [(abs((date.fromisoformat(x["date"]) - day).days), i, x) for i, x in enumerate(self.pairs.get((OWN.get(r["league"], r["league"]), self.clubs.of(r["home"])[0], self.clubs.of(r["away"])[0]), ()))]
        return min(far)[2] if far and min(far)[0] <= days else None


def turn(r):
    """A row of an odds feed with its two sides changed over."""
    for a, b in (("odds_h", "odds_a"), ("best_h", "best_a")):
        if a in r:
            r[a], r[b] = r[b], r[a]
    for k in ("odds", "all", "pin"):
        if r.get(k):
            r[k] = tuple(r[k])[::-1]
    if r.get("best_bk"):
        r["best_bk"] = names.turned(r["best_bk"])
    if isinstance(r.get("best"), dict):
        r["best"] = {names.turned(k): v for k, v in r["best"].items()}


def follow(conn, games, today, days=0):
    """games: what a feed the app goes by (football-data, a season list) has on, just saved. A line of that day which is one of theirs, with a club the app does not know by that name or the two sides the
    wrong way round, goes into theirs. days: how far off an older date of the same game may be; a season list is slow to hear of a new date, football-data is not."""
    there, leagues = {(g["date"], g["home"], g["away"]) for g in games}, {g["league"] for g in games}
    odd = [f for f in coming(conn, today) if f["league"] in leagues and (f["date"], f["home"], f["away"]) not in there]
    on = Listed(conn, [g for g in games if g["date"] >= today]) if odd else None
    for f in odd:
        x, way = on.find(f, least=2)
        if days and not x:
            x, way = on.elsewhere(f, days), 1
        if x and (days or x["date"] == f["date"]):
            names.move(conn, f, x["date"], x["home"], x["away"], way)


def settle(conn, today):
    """The odds feeds' own lines ("OA:...") find their game, and so does a cup tie an odds feed put under the league both clubs play in. A game only an odds feed has on joins the competition it belongs
    to when the app knows both clubs: then My model can forecast it, and its result is found."""
    rows, clubs = coming(conn, today), Clubs(conn)
    cups = Listed(conn, [f for f in rows if is_cup(f["league"])], clubs)
    stay, fed = [], []
    for f in rows:
        x, way = cups.find(f, least=4) if f["league"][:3] not in ("EX:", "OA:") else (None, 0)
        if x:
            names.move(conn, f, x["date"], x["home"], x["away"], way)
        else:
            (fed if f["league"].startswith("OA:") else stay).append(f)
    listed = Listed(conn, stay, clubs)
    for f in sorted(fed, key=lambda f: -clubs.knows(f["home"]) - clubs.knows(f["away"])):             # of two such lines for one game the better known names stay
        x, way = listed.find(f)
        code = OWN.get(f["league"])
        if not x and code and code.startswith("EX:"):
            x, way = listed.elsewhere(f), 1                                                           # ESPN says which day
        if x:
            names.move(conn, f, x["date"], x["home"], x["away"], way)
            continue
        if code and clubs.knows(f["home"]) and clubs.knows(f["away"]):
            conn.execute("UPDATE fixtures SET league=? WHERE rowid=?", (code, f["id"]))
            names.relabel(conn, f["date"], f["home"], f["away"])
            f["league"] = code
        listed.add(f)


def trim(conn, code, on, off, whole, today, clubs=None):
    """ESPN's lists of one competition, just read and saved. on: every game it has on, whatever its state; off: the pairs put off or called off; whole: the months ("2027-01") whose list came complete.
    A line ESPN no longer has goes into the game it became, or goes altogether. Returns the clubs, for the next competition."""
    there = {(g["date"], g["home"], g["away"]) for g in on}
    odd = [f for f in coming(conn, today, code) if (f["date"], f["home"], f["away"]) not in there]
    if not odd:
        return clubs
    lately = (date.fromisoformat(today) - timedelta(4)).isoformat()                                   # a game brought forward may be over; an older one is another game
    listed = Listed(conn, [g for g in on if g["date"] >= lately], clubs)
    for f in odd:
        x, way = listed.elsewhere(f, 60), 1
        if not x:
            x, way = listed.find(f)
        if not x:                                                                                     # both spellings of a renamed club can stand among the past results
            x, way = listed.find(f, least=3, sure=False)
        if x:
            names.move(conn, f, x["date"], x["home"], x["away"], way)
            continue
        day = date.fromisoformat(f["date"])
        read = {(day + timedelta(n)).isoformat()[:7] for n in (-1, 0, 1)} <= whole                    # ESPN's day is American: a month's first and last night can stand in the next list
        if (f["home"], f["away"]) in off or read and not _on_offer(conn, f, lately):
            conn.execute("DELETE FROM fixtures WHERE rowid=?", (f["id"],))
    return listed.clubs


def _on_offer(conn, f, since):
    """Has an odds feed had a price for it these last days? Then it is on, whatever ESPN's list holds."""
    try:
        return conn.execute("SELECT 1 FROM ext_lines WHERE date=? AND home=? AND away=? AND source IN ('oddsapi', 'propline', 'pinnacle') AND fetched>=?",
                            (f["date"], f["home"], f["away"], since)).fetchone() is not None
    except Exception:
        return False                       # the table is made with the first price line

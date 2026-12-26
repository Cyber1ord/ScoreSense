"""Puts the clubs of Africa and South America that play in no league of the game behind the others (all old numbers stay), and the African cups as they stand.
python3 continents.py FETCHDIR(world.py) CONTDIR(continents_fetch.py) world.json"""
import collections, datetime as dt, glob, json, os, random, re, sys
WD, C, FILE = sys.argv[1], sys.argv[2].rstrip('/') + '/', sys.argv[3]; HERE = os.path.dirname(os.path.abspath(__file__)); sys.argv = ['x', WD, FILE]; sys.path.insert(0, HERE)
import world as W
J = lambda p: json.load(open(p)) if os.path.exists(p) else {}
D = json.load(open(FILE)); assert not any(l[0] == 'x.egyp' for l in D['leagues']), 'they are in it already'
now = dt.date.fromisoformat(D['made']); epoch = dt.date(1970, 1, 1); today = (now - epoch).days; idx = {str(c[0]): k for k, c in enumerate(D['clubs'])}; nix = {n: k for k, n in enumerate(D['nations'])}; land_of, hidden, grounds = {}, {}, {}
SAY = {'Czech Republic': 'Czechia', 'Türkiye': 'Turkey'}
RICH = {'Egypt': .07, 'Morocco': .06, 'Tunisia': .04, 'Algeria': .045, 'Tanzania': .025, 'Libya': .035, 'Bolivia': .02, 'Venezuela': .02}
# country and how strong, on the scale of all others (Sundowns have 71, Boca 74.8, a Premier League side 79)
GUESTS = {'10207': ('Egypt', 72.0), '20220': ('Egypt', 71.5), '8392': ('Egypt', 70.5), '132883': ('Egypt', 65.5), '8377': ('Tunisia', 70.5), '18816': ('Tunisia', 67.5), '8380': ('Tunisia', 67.5), '133107': ('Tunisia', 64.0),
          '19221': ('Morocco', 70.5), '21801': ('Morocco', 70.0), '8618': ('Morocco', 69.0), '132912': ('Morocco', 68.5), '7517': ('Algeria', 69.0), '7501': ('Algeria', 69.0), '20853': ('Algeria', 68.5), '19417': ('Algeria', 64.5),
          '18832': ('Sudan', 68.0), '18831': ('Sudan', 64.0), '18827': ('Libya', 68.0), '19414': ('Tanzania', 67.5), '19223': ('Tanzania', 67.5), '131551': ('Tanzania', 65.5), '131549': ('Tanzania', 65.5),
          '19436': ('Angola', 67.0), '19159': ('Angola', 65.0), '132914': ('Angola', 63.0), '10674': ('Congo DR', 67.0), '22429': ('Congo DR', 63.0), '19217': ('Ivory Coast', 65.0), '20216': ('Ivory Coast', 63.5),
          '20219': ('Mauritania', 63.5), '18822': ('Guinea', 63.0), '8062': ('Zambia', 63.0), '132911': ('Cameroon', 61.5), '22425': ('Mozambique', 62.0), '21800': ('Mali', 61.5), '22077': ('Mali', 62.5), '21806': ('Togo', 61.5),
          '132916': ('Rwanda', 62.5), '7979': ('Rwanda', 61.0),
          '2681': ('Bolivia', 68.0), '19425': ('Bolivia', 66.0), '2687': ('Bolivia', 65.5), '6051': ('Bolivia', 60.5), '10311': ('Bolivia', 62.0), '6046': ('Bolivia', 60.5), '9497': ('Bolivia', 61.5), '2682': ('Bolivia', 60.5),
          '4818': ('Venezuela', 65.5), '17090': ('Venezuela', 65.5), '6037': ('Venezuela', 65.0), '10094': ('Venezuela', 64.5), '18995': ('Venezuela', 64.0), '13481': ('Venezuela', 63.0), '6762': ('Venezuela', 62.5), '6038': ('Venezuela', 61.5)}
SAID = {'22429': 'Maniema Union', '132911': 'Colombe', '132914': 'Wiliete', '132912': 'MAS Fès', '19221': 'RS Berkane', '8377': 'Espérance', '18832': 'Al Hilal', '19159': '1º de Agosto', '8380': 'CS Sfaxien', '133107': 'ES Zarzis', '22425': 'Black Bulls', '18827': 'Ahli Tripoli', '131549': 'Singida', '20219': 'Nouadhibou', '6038': 'Est. Mérida', '18995': 'Puerto Cabello', '17090': 'La Guaira', '4818': 'Táchira', '10094': 'UCV'}
# the page has black for whoever it does not know: the shirts they really wear, first and second
WEAR = {'10207': 'c8102e ffffff', '20220': '7fc4e8 1b2a4a', '8392': 'ffffff c8102e', '132883': 'e4572e 14213d', '8377': 'd71920 f7c600', '18816': 'c8102e ffffff', '8380': 'ffffff 111111', '133107': 'd71920 ffffff',
        '19221': 'f57c00 111111', '21801': 'b3122a 0b6b3a', '8618': '00843d ffffff', '132912': 'f7c600 111111', '7517': 'c8102e 111111', '7501': '00843d c8102e', '20853': 'c8102e ffffff', '19417': 'f7c600 00843d',
        '18832': '1746a2 ffffff', '18831': 'd71920 f7c600', '18827': '00843d ffffff', '19414': 'd4001a ffffff', '19223': 'f7d117 00843d', '131551': '3c8fd6 ffffff', '131549': 'f7c600 111111',
        '19436': 'f7c600 1746a2', '19159': 'c8102e 111111', '10674': '111111 ffffff', '19217': 'f7d117 111111', '20219': 'f57c00 ffffff', '18822': 'd71920 ffffff', '8062': 'd71920 ffffff', '22425': '111111 f7c600',
        '21800': '111111 ffffff', '22077': 'ffffff 3c8fd6', '21806': 'f7c600 00843d', '132916': '111111 ffffff', '7979': '1f5fbf ffffff', '132914': '1b7a43 ffffff', '132911': '1f7a3d f7c600', '22429': '00843d f7c600'}
CUPS = [('caf.champions', 'CAF Champions League', 13), ('caf.confed', 'Confederation Cup', 14)]
text = open(HERE + '/cups.py').read(); part = lambda name: re.search(rf'^def {name}\(.*?(?=^\S|\Z)', text, re.S | re.M).group(0)
for name in ('sides', 'game', 'club'): exec(part(name))


def league(land):
    if land not in hidden:
        south = land in ('Bolivia', 'Venezuela'); hidden[land] = len(D['leagues']); D['leagues'].append(['x.' + re.sub(r'[^a-z]', '', land.lower())[:4], land, land, 9, '02-01' if south else '08-08', '11-28' if south else '05-30', 0, 0, RICH.get(land, .015)])
    return hidden[land]


def events(c):
    out = {}
    for p in sorted(glob.glob(C + f'f_{c}_*.json')):
        for e in J(p).get('events', []): out[e['id']] = e
    return sorted(out.values(), key=lambda e: e['date'])


def strict(p, land):
    """the names a country has"""
    n = SAY.get(p.get('citizenship'), p.get('citizenship')); return n == land or not n


if __name__ == '__main__':
    names = collections.defaultdict(lambda: [collections.Counter(), collections.Counter()]); used = {p[1] for p in D['players']}; pid = min(used) - 1; team = {}; lands = set(D['nations'])
    for p in glob.glob(C + 'f_*.json'):
        for e in J(p).get('events', []):
            for t in sides(e): team[t['team']['id']] = t['team']
            n = (e['competitions'][0].get('venue') or {}).get('fullName')
            if n: grounds.setdefault(sides(e)[0]['team']['id'], n)
    for p in glob.glob(C + 'team_*.json'):
        t = J(p).get('team')
        if t: team.setdefault(t['id'], t)
    for i, (land, _) in GUESTS.items():                                        # names of a country nobody came from so far: from its own squads
        if land not in nix: nix[land] = len(D['nations']); D['nations'].append(land)
    more = collections.defaultdict(lambda: [collections.Counter(), collections.Counter()])
    for i, (land, _) in GUESTS.items():
        for p in J(f'{C}r_{i}.json').get('athletes', []):
            f, l = (p.get('firstName') or '').strip(), (p.get('lastName') or '').strip()
            if strict(p, land) and f and l and ' ' not in f: more[land][0][f] += 1; more[land][1][l] += 1
    for land, (f, l) in more.items():
        old = D['names'].get(str(nix[land]), [[], []]); D['names'][str(nix[land])] = [list(dict.fromkeys(old[0] + [k for k, _ in f.most_common()]))[:260], list(dict.fromkeys(old[1] + [k for k, _ in l.most_common()]))[:420]]
    n0 = len(D['players'])
    for i, (land, S) in GUESTS.items():
        assert i not in idx, i
        if i in WEAR: team[i] = {**team[i], **dict(zip(('color', 'alternateColor'), WEAR[i].split()))}
        club(team[i], land, S, 'guest'); k = D['clubs'][idx[i]]; k[2] = SAID.get(i, k[2]); mine = [p for p in D['players'][n0:] if p[0] == idx[i]]
        print(f'{k[1][:30]:30} {k[2]:16} {land:12} {len(mine)} men, invented {sum(p[1] < 0 for p in mine)}, {k[7]}')
    for c, name, rank in CUPS:
        ev = [e for e in events(c) if e['season'].get('slug') == 'group-stage']; g = [game(e)[:5] for e in ev]; groups = []
        for x in g:                                                            # who meets each other is one group
            at = [q for q in groups if x[1] in q or x[2] in q]
            for q in at: groups.remove(q)
            groups.append(set().union({x[1], x[2]}, *at))
        first = {'caf.champions': ['8377', '8392', '19221', '20220'], 'caf.confed': ['10207', '18827', '20853', '7517']}[c]; groups = [sorted(next(q for q in groups if idx[i] in q)) for i in first]; assert [len(q) for q in groups] == [4] * 4
        D['cups'].append([c, name, 'Africa', rank, 'groups', g, groups]); print(name, len(g), 'matches', sum(x[3] < 0 for x in g), 'to come', [[D['clubs'][k][2] for k in q] for q in groups])
    json.dump(D, open(FILE, 'w'), ensure_ascii=False, separators=(',', ':')); print(len(D['clubs']), 'clubs', len(D['players']) - n0, 'new players', len(D['leagues']), 'leagues', len(D['nations']), 'nations', os.path.getsize(FILE) // 1024, 'KB', set(D['nations']) - lands)

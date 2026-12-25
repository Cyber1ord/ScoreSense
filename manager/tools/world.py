"""From the fetched pages to the world of the game: clubs, players with ratings, tables, matches to come, kits.
python3 world.py FETCHDIR OUT.json
ESPN has no ratings. Every rating is worked out here: the club's strength, a man's part in it, his goals and passes, his age."""
import collections, datetime as dt, glob, json, math, os, random, re, sqlite3, sys, unicodedata, urllib.request, zlib
W, OUT = sys.argv[1] + '/', sys.argv[2]
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
from scoresense import simulator as sim, strips
TODAY = '2026-12-25'
# name, country, level, how good an average first team is here, first and last weekend, up and down, places in Europe and the like
LEAGUES = {
    'eng.1': ('Premier League', 'England', 1, 79.5, '08-15', '05-23', 0, 3, 1.0), 'eng.2': ('Championship', 'England', 2, 70.8, '08-08', '05-02', 3, 3, .30), 'eng.3': ('League One', 'England', 3, 63.5, '08-08', '05-02', 3, 3, .07), 'eng.4': ('League Two', 'England', 4, 59.5, '08-08', '05-02', 3, 0, .035),
    'esp.1': ('La Liga', 'Spain', 1, 77.8, '08-15', '05-23', 0, 3, .62), 'esp.2': ('La Liga 2', 'Spain', 2, 68.6, '08-15', '05-30', 3, 0, .09), 'ger.1': ('Bundesliga', 'Germany', 1, 77.4, '08-22', '05-15', 0, 2, .60), 'ger.2': ('2. Bundesliga', 'Germany', 2, 68.8, '08-08', '05-16', 2, 0, .13),
    'ita.1': ('Serie A', 'Italy', 1, 77.2, '08-22', '05-23', 0, 3, .52), 'ita.2': ('Serie B', 'Italy', 2, 68.0, '08-22', '05-15', 3, 0, .08), 'fra.1': ('Ligue 1', 'France', 1, 75.4, '08-15', '05-22', 0, 2, .36), 'fra.2': ('Ligue 2', 'France', 2, 66.8, '08-08', '05-15', 2, 0, .06),
    'ned.1': ('Eredivisie', 'Netherlands', 1, 71.4, '08-08', '05-16', 0, 0, .17), 'por.1': ('Primeira Liga', 'Portugal', 1, 71.2, '08-08', '05-16', 0, 0, .17), 'sco.1': ('Premiership', 'Scotland', 1, 67.2, '08-01', '05-15', 0, 0, .09), 'bel.1': ('Pro League', 'Belgium', 1, 70.2, '07-25', '05-16', 0, 0, .13),
    'tur.1': ('Super Lig', 'Turkey', 1, 71.2, '08-08', '05-16', 0, 0, .19), 'gre.1': ('Super League', 'Greece', 1, 68.6, '08-22', '05-09', 0, 0, .08), 'rsa.1': ('Premiership', 'South Africa', 1, 63.4, '08-08', '05-22', 0, 0, .035), 'usa.1': ('MLS', 'United States', 1, 67.8, '02-20', '10-23', 0, 0, .17),
    'mex.1': ('Liga MX', 'Mexico', 1, 69.0, '07-11', '05-09', 0, 0, .14), 'arg.1': ('Liga Profesional', 'Argentina', 1, 69.2, '01-23', '11-20', 0, 0, .09), 'ksa.1': ('Saudi Pro League', 'Saudi Arabia', 1, 70.6, '08-15', '05-22', 0, 0, .34), 'den.1': ('Superliga', 'Denmark', 1, 67.6, '07-18', '05-23', 0, 0, .08),
    'swe.1': ('Allsvenskan', 'Sweden', 1, 65.2, '04-03', '11-06', 0, 0, .05), 'aut.1': ('Bundesliga', 'Austria', 1, 67.2, '08-01', '05-22', 0, 0, .07), 'sui.1': ('Super League', 'Switzerland', 1, 67.4, '07-25', '05-22', 0, 0, .08), 'aus.1': ('A-League', 'Australia', 1, 62.6, '10-16', '05-09', 0, 0, .04),
    'jpn.1': ('J1 League', 'Japan', 1, 67.6, '08-08', '06-05', 0, 0, .10), 'chn.1': ('Super League', 'China', 1, 62.4, '03-06', '11-06', 0, 0, .06), 'ind.1': ('Super League', 'India', 1, 57.4, '09-12', '04-18', 0, 0, .02), 'nga.1': ('Premier League', 'Nigeria', 1, 60.6, '08-29', '06-06', 0, 0, .012)}
POS = ['GK', 'RB', 'CB', 'LB', 'DM', 'CM', 'AM', 'RW', 'LW', 'ST']; PI = {p: i for i, p in enumerate(POS)}
PLACE = {'4-2-3-1': 'GK RB LB DM CB CB RW CM ST AM LW', '4-4-2': 'GK RB LB CM CB CB RW CM ST ST LW', '3-4-2-1': 'GK RB LB CB CB CB CM CM ST AM AM', '4-3-3': 'GK RB LB DM CB CB CM CM ST RW LW', '4-1-4-1': 'GK RB LB DM CB CB RW CM ST CM LW', '3-4-3': 'GK RB LB CB CB CB CM CM ST RW LW',
         '3-5-2': 'GK RB LB CB CB CB CM CM ST ST AM', '5-3-2': 'GK RB LB CB CB CB CM CM ST ST CM', '3-4-1-2': 'GK RB LB CB CB CB CM CM AM ST ST', '5-4-1': 'GK RB LB CB CB CB RW CM ST CM LW', '3-1-4-2': 'GK RB LB DM CB CB CB CM ST ST CM', '4-1-3-2': 'GK RB LB DM CB CB RW AM ST ST LW', '4-4-1-1': 'GK RB LB CM CB CB RW CM ST AM LW'}
ABBR = {'G': 'GK', 'LB': 'LB', 'RB': 'RB', 'CD': 'CB', 'SW': 'CB', 'DM': 'DM', 'CM': 'CM', 'AM': 'AM', 'LM': 'LW', 'RM': 'RW', 'LF': 'LW', 'RF': 'RW', 'F': 'ST', 'CF': 'ST'}
SHORT = {'Middlesbrough': 'Middlesbrough', 'Internazionale': 'Inter', 'Sanfrecce Hiroshima': 'Hiroshima', 'Mamelodi Sundowns': 'Sundowns', 'Orlando Pirates': 'Pirates', 'Kaizer Chiefs': 'Chiefs', 'Greuther Fürth': 'Fürth', 'Manchester United': 'Man United', 'Nottingham Forest': 'Forest', 'Wolverhampton Wanderers': 'Wolves', 'Paris Saint-Germain': 'PSG', 'Borussia Mönchengladbach': 'Gladbach'}
J = lambda p: json.load(open(p)) if os.path.exists(p) else {}
plain = lambda s: re.sub(r'[^a-z0-9 ]', '', unicodedata.normalize('NFKD', s.replace('ø', 'o').replace('Ø', 'O').replace('ł', 'l').replace('đ', 'd').replace('ı', 'i')).encode('ascii', 'ignore').decode().lower()).strip()


def last_table(l):
    p = f'{W}l_{l}.json'
    if not os.path.exists(p):
        with urllib.request.urlopen(urllib.request.Request(f'https://site.api.espn.com/apis/v2/sports/soccer/{l}/standings?season=2025', headers={'User-Agent': 'Mozilla/5.0'}), timeout=40) as r: json.dump(json.load(r), open(p, 'w'))
    return J(p)


def rows(d):
    """{club: [played, won, drawn, lost, for, against, points]} over all groups of a table"""
    out = {}
    for c in d.get('children') or []:
        for e in c.get('standings', {}).get('entries', []):
            s = {k['name']: k.get('value') for k in e['stats']}; g = lambda *n: next((s[k] for k in n if s.get(k) is not None), 0)
            v = [int(g(k) or 0) for k in ('gamesPlayed', 'wins', 'ties', 'losses', 'pointsFor', 'pointsAgainst', 'points')]
            if e['team']['id'] not in out or v[0] > out[e['team']['id']][0]: out[e['team']['id']] = v
    return out


# ---- kits: the well-known ones from strips.py, the others in the two colours ESPN gives
db = sqlite3.connect('/tmp/sim_wk.db'); OURS = dict(db.execute('select alias, canonical from aliases').fetchall()); OURS.update(dict(db.execute('select theirs, ours from espn_names').fetchall()))
HOME = {plain(k): k for k in strips.HOME}
EXTRA = {'Internazionale': 'Inter', 'AC Milan': 'Milan', 'AS Roma': 'Roma', 'Atlético Madrid': 'Ath Madrid', 'Athletic Club': 'Ath Bilbao', 'Real Sociedad': 'Sociedad', 'Real Betis': 'Betis', 'Paris Saint-Germain': 'Paris SG', 'Bayern Munich': 'Bayern Munich', 'Borussia Dortmund': 'Dortmund', 'Bayer Leverkusen': 'Leverkusen',
         'Eintracht Frankfurt': 'Ein Frankfurt', 'FC Cologne': 'FC Koln', '1. FC Köln': 'FC Koln', 'Borussia Mönchengladbach': "M'gladbach", 'Rangers': 'Rangers', 'Remo Stars': None, 'Sporting CP': 'Sp Lisbon', 'Braga': 'Sp Braga', 'Queens Park Rangers': 'QPR', 'Rayo Vallecano': 'Vallecano', 'Celta Vigo': 'Celta', 'Hellas Verona': 'Verona', 'FC Porto': 'Porto', 'Union St.-Gilloise': 'St. Gilloise', 'Standard Liege': 'Standard'}


def strip(name, short, col):
    for n in (EXTRA.get(name), OURS.get(name), name, short):
        if n and plain(n) in HOME: k = strips.HOME[HOME[plain(n)]]; return {'weave': sim._strip('', '', n)['weave'], **k}, True
    c = [f'#{x}' for x in col if x and len(x) == 6] or list(sim.OTHERS[zlib.crc32(name.encode()) % len(sim.OTHERS)])
    return sim._strip(c[0], next((x for x in c if sim.far(x, c[0]) > 120), sim._read(c[0])), name), False


def dressed(kit):
    """with the colours of numbers; as a short list"""
    s = kit['shirt']; ink = kit['trim'] if sim.far(kit['trim'], s) > 300 else sim._read(s); low = next((c for c in (ink, s) if sim.far(c, kit['shorts']) > 250), sim._read(kit['shorts']))
    look = {None: 0, 'stripes': 1, 'rings': 2, 'halves': 3, 'sash': 4, 'band': 5, 'column': 6, 'checks': 7, 'slant': 8}[kit['look']]
    return [s, kit['sleeve'], kit['shorts'], kit['socks'], kit['trim'], kit['second'] or s, ink, low, sim._read(ink) if look else '', look, 9 if kit['weave'] is None else kit['weave']]


def change(kit, name, col):
    """what they wear away when the shirts are too much alike"""
    c = [f'#{x}' for x in col if x and len(x) == 6]; s = next(x for x in (*c, *sim.PLAIN) if not any(sim.alike(x, y) for y in sim._seen(kit))); return {**sim._strip(s, sim._read(s), name), 'shorts': s}


def venue_facts():
    """where each club plays at home and how many people came at most"""
    where, crowd = collections.defaultdict(collections.Counter), collections.defaultdict(int); att = {os.path.basename(p)[2:-5]: J(p).get('crowd') for p in glob.glob(W + 'm_*.json')}
    for p in glob.glob(W + 'f_*.json'):
        for e in J(p).get('events', []):
            c = e['competitions'][0]; h = next(t['team']['id'] for t in c['competitors'] if t['homeAway'] == 'home'); v = (c.get('venue') or {}).get('fullName')
            if v: where[h][v] += 1
            crowd[h] = max(crowd[h], c.get('attendance') or 0, att.get(e['id']) or 0)
    return where, crowd


def line_games(a, l, i):
    """matches this club has played this season"""
    return max([a[0]] + [stat(p, 'appearances') for p in J(f'{W}r_{l}_{i}.json').get('athletes', [])] or [1]) or 1


def positions():
    pos = collections.defaultdict(collections.Counter)
    for p in glob.glob(W + 'm_*.json'):
        for r in J(p).get('rosters', []):
            pl = PLACE.get(r.get('formation') or '', '').split()
            for i, a, start, k in r['men']:
                if not i or not start: continue
                q = pl[int(k) - 1] if pl and k and str(k).isdigit() and 1 <= int(k) <= 11 else ABBR.get((a or '').split('-')[0])
                if q: pos[i][q] += 1
    return pos


def stat(p, n):
    for c in ((p.get('statistics') or {}).get('splits') or {}).get('categories', []):
        for s in c['stats']:
            if s['name'] == n: return s.get('value') or 0
    return 0


def guess(line, num, cm, r):
    """a position for a man nobody has seen in a line-up"""
    if line == 'G': return 'GK'
    if line == 'D': return {'2': 'RB', '3': 'LB'}.get(num) or ('CB' if cm and cm >= 186 or num in ('4', '5', '6') else r.choice(['CB', 'CB', 'RB', 'LB'] if not cm or cm > 180 else ['RB', 'LB', 'RB', 'LB', 'CB']))
    if line == 'M': return {'6': 'DM', '8': 'CM', '10': 'AM', '7': 'RW', '11': 'LW', '4': 'DM'}.get(num) or r.choice(['DM', 'CM', 'CM', 'CM', 'AM', 'AM', 'RW', 'LW'])
    return {'9': 'ST', '7': 'RW', '11': 'LW'}.get(num) or ('ST' if cm and cm >= 185 else r.choice(['ST', 'ST', 'RW', 'LW']))


def facts():
    """facts.txt: seats, strength of the best clubs, how good the best-known men are"""
    out, part = {'seats': {}, 'level': {}, 'players': {}, 'looks': {}}, None
    for x in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'facts.txt'), encoding='utf8'):
        x = x.strip()
        if x.startswith('['): part = x[1:-1]
        elif x and x[0] != '#':
            k, *v = x.split('|'); out[part][plain(k) if part in ('players', 'looks') else k] = (float(v[0]), v[1].split()) if part == 'players' else v[0] if part == 'looks' else float(v[0])
    return out


WANT = {'F': .42, 'M': .17, 'D': .055, 'G': 0}; GAIN = {'F': 5.5, 'M': 7.5, 'D': 8, 'G': 0}


def season(S, base, line, games, app, sub, g, s):
    """one season of a man at a club: (rating it speaks for, how much it says)"""
    m = (app - sub) * 82 + sub * 22; n = m / 90; share = min(1, n / max(1, games)); r = S + .9 - 8.5 * math.exp(-3.4 * share)
    if n > 2 and line != 'G': want = WANT[line] * math.exp((S - base) / 22); r += max(-1.5, min(4.5, ((g + .6 * s + want * 5) / (n + 5) - want) * GAIN[line]))
    return r, n


def rating(S, line, age, seen, r):
    """what a man can do today and what he may still reach. seen: [(rating, matches, weight)] of this season and the last"""
    young = {16: -25, 17: -23, 18: -21, 19: -18, 20: -15, 21: -12.5, 22: -10.5}.get(int(age), -25 if age < 16 else -8.5) * min(1, (S - 35) / 48)
    if line == 'G': young = min(young * .85, -9 * min(1, (S - 35) / 48))
    w = sum(n * k for _, n, k in seen); v = (sum(x * n * k for x, n, k in seen) + 7 * (S + young)) / (w + 7) + r.gauss(0, .9)
    v += (.4 if 24 <= age < 30 else -.4 if age > 32 else 0); v = max(38, min(92, v)); peak = 30 if line == 'G' else 27
    if age >= peak: return v, v
    left = peak - age; rate = math.exp(r.gauss(-.25, .5)) * (1 + .5 * min(1, w / 18) * (age < 22)); hidden = max(0, S - v - 6) * .3 * (age < 22)          # a boy in a big club's school is there for a reason
    return v, min(95, v + 22, v + (left ** .92 * rate + hidden) * max(.3, min(1, (97 - v) / 20)))


if __name__ == '__main__':
    FACT = facts(); FIT = json.load(open(W + '../strength.json')); strong, bases, wait, found = {}, {}, [], set(); where, crowd = venue_facts(); pos = positions(); nations, clubs, players, leagues, fixtures, seen_kit = [], [], [], [], [], [0, 0]; nix = {}; idx = {}
    names = collections.defaultdict(lambda: [collections.Counter(), collections.Counter()]); now = dt.date.fromisoformat(TODAY); every = {}
    for l in LEAGUES: every[l] = [x['team'] for x in J(f'{W}t_{l}.json')['sports'][0]['leagues'][0]['teams']]
    last = {l: rows(last_table(l)) for l in LEAGUES}
    for li, (l, (nm, country, level, base, start, end, up, down, rich)) in enumerate(LEAGUES.items()):
        this = rows(J(f'{W}s_{l}.json')); T = []
        if l in ('swe.1', 'chn.1', 'nga.1', 'usa.1'): prev, this_ = this if l != 'swe.1' else last[l], {}
        else: prev, this_ = last[l], this
        leagues.append([l, nm, country, level, start, end, up, down, rich])
        for t in every[l]:
            i = t['id']; a = this_.get(i, [0] * 7); b = prev.get(i); off = 0
            if not b:                                                          # promoted or relegated: last year's table of the neighbouring league, moved by the difference between the two
                for m in LEAGUES:
                    if m != l and i in last[m]: b = last[m][i]; off = (LEAGUES[m][3] - base) / 7.5
            gd = lambda x: ((x[4] - x[5]) / x[0] * .75 + (x[6] / x[0] - 1.36) * .55) if x and x[0] else 0
            na, nb = a[0], min(38, b[0]) * .55 if b else 0; q = (gd(a) * na + (gd(b) + off) * nb) / (na + nb + 7) if na + nb else 0; T.append((t, a, q))
        got = [FIT[t['id']] for t, _, _ in T if t['id'] in FIT]; mid = sum(got) / max(1, len(got))
        for t, a, q in T:
            i = t['id']; x = (FIT[i] - mid) * 8.5 if i in FIT else q * 7; x = x * .6 + q * 7 * .4; S = FACT['level'].get(t['displayName'], base + 9.5 * math.tanh(x / 9.5)); k, known = strip(t['displayName'], t.get('shortDisplayName') or '', (t.get('color'), t.get('alternateColor'))); seen_kit[known] += 1; c = idx[i] = len(clubs)
            seats = max(int(crowd[i] * 1.02), int({1: 9000, 2: 7000, 3: 4500, 4: 3000}[level] * (1.7 if rich > .3 else 1) * math.exp((S - base) / 11))); seats = int(FACT['seats'].get(t['displayName'], round(seats / 100) * 100)); strong[i] = S; bases[i] = base; v = where[i].most_common(1)
            col = (t.get('color'), t.get('alternateColor'))
            clubs.append([int(i), t['displayName'], SHORT.get(t['displayName'], (t.get('shortDisplayName') or t['displayName']).strip()), (t.get('abbreviation') or t['displayName'][:3]).upper(), li, round(S, 1), seats, v[0][0] if v else 'Home ground', dressed(k), dressed(change(k, t['displayName'], col)), a])
            wait.append((l, li, i, c, S, base, country, line_games(a, l, i)))
        ev = {}
        for p in glob.glob(f'{W}f_{l}_*.json'):
            for e in J(p).get('events', []):
                c = e['competitions'][0]['competitors']; h, w = (next(t['team']['id'] for t in c if t['homeAway'] == s) for s in ('home', 'away')); done = ((e.get('status') or {}).get('type') or {}).get('completed')
                if e['date'][:10] >= TODAY and not done and h in idx and w in idx and l != 'swe.1': ev[e['id']] = [li, (dt.date.fromisoformat(e['date'][:10]) - dt.date(1970, 1, 1)).days, idx[h], idx[w]]
        fixtures += sorted(ev.values(), key=lambda x: x[1])
        print(l, len(T), 'clubs', 'best', sorted([(c[5], c[2]) for c in clubs if c[4] == li], reverse=True)[:3], 'weakest', min((c[5], c[2]) for c in clubs if c[4] == li), len(ev), 'matches')
    # last season: {man: [(club, league, games of the club, app, sub, goals, passes)]}
    old = collections.defaultdict(list)
    for l in LEAGUES:
        for p in glob.glob(f'{W}p_{l}_*.json'):
            i = p.split('_')[-1][:-5]; d = J(p); n = max([v[0] for v in d.values()] or [1])
            for k, v in d.items(): old[k].append((i, l, n, *v))
    # two men with the same name: facts.txt means the one at the stronger club, and a keeper is a keeper
    meant = {}
    for l, li, i, c, S, *_ in wait:
        for p in J(f'{W}r_{l}_{i}.json').get('athletes', []):
            n = plain(p['displayName']); f = FACT['players'].get(n)
            if f and (f[1][0] == 'GK') == (((p.get('position') or {}).get('abbreviation') or 'M') == 'G') and S > meant.get(n, (0, 0))[0]: meant[n] = (S, p['id'])
    for l, li, i, c, S, base, country, played in wait:
        squad = []
        for p in J(f'{W}r_{l}_{i}.json').get('athletes', []):
            r = random.Random(int(p['id'])); line = (p.get('position') or {}).get('abbreviation') or 'M'; line = line if line in 'GDMF' else 'M'; num = str(p.get('jersey') or ''); cm = round(p['height'] * 2.54) if p.get('height') else 0
            born = (p.get('dateOfBirth') or '')[:10] or str(now - dt.timedelta(int((p.get('age') or r.choice([19, 21, 23, 25, 27, 29])) * 365.25 + r.randint(20, 340)))); age = (now - dt.date.fromisoformat(born)).days / 365.25
            if not 14.5 < age < 45: continue
            app, sub, g, s = stat(p, 'appearances'), stat(p, 'subIns'), stat(p, 'totalGoals'), stat(p, 'goalAssists'); seen = [(*season(S, base, line, played, app, sub, g, s), 1.0)]
            if l in ('swe.1', 'chn.1', 'usa.1'): seen[0] = (*seen[0][:2], .8)
            for ci, cl, n, a1, a2, a3, a4 in old.get(p['id'], []):
                if cl == l and ci == i and l in ('swe.1',): continue
                b0 = LEAGUES[cl][3]; seen.append((*season(strong.get(ci, b0 - 4), bases.get(ci, b0), line, n, a1, a2, a3, a4), .7))
            nat = p.get('citizenship') or country
            if nat not in nix: nix[nat] = len(nations); nations.append(nat)
            q = pos[p['id']]; first = q.most_common(1)[0][0] if q else guess(line, num, cm, r)
            if (first == 'GK') != (line == 'G'): first = guess(line, num, cm, r)
            also = [x for x, _ in q.most_common(3)[1:] if x != 'GK' and first != 'GK']
            o, top = rating(S, line, age, seen, r); fn, ln = (p.get('firstName') or '').strip(), (p.get('lastName') or '').strip(); f = FACT['players'].get(plain(p['displayName'])) if meant.get(plain(p['displayName']), (0, 0))[1] == p['id'] else None
            if f and abs(f[0] - o) < 20: found.add(plain(p['displayName'])); d = f[0] - o; o = f[0]; top = max(o, min(95, top + d * .6)); also = f[1][1:] or [x for x in also if x != f[1][0]]; first = f[1][0]
            if fn and ln and ' ' not in fn: names[nat][0][fn] += 1
            if ln: names[nat][1][ln] += 1
            squad.append([int(p['id']), p['displayName'], (dt.date.fromisoformat(born) - dt.date(1970, 1, 1)).days, nix[nat], PI[first], [PI[x] for x in also], round(o, 1), round(top, 1), int(num) if num.isdigit() else 0, cm, int(app), int(g), int(s)] + [FACT['looks'][x] for x in [plain(p['displayName'])] if x in FACT['looks'] and o > 74])
        keep = sorted(squad, key=lambda x: -(x[6] + max(0, x[7] - x[6]) * .35)); gk = [x for x in keep if x[4] == 0][:3]; rest = [x for x in keep if x[4]][:29]; players += [[c] + x for x in gk + rest]
    # nobody plays for two clubs: a man who has moved still stands in the old club's list. He belongs where he plays more of the matches; when that is about equal, where the season began later
    begun = [dt.date(2026, *map(int, str(x[4]).split('-')[-2:])) for x in leagues]; where_ = collections.defaultdict(list)
    for q in players: where_[q[1]].append(q)
    for v in where_.values():
        if len(v) > 1:
            v.sort(key=lambda q: -(q[11] / max(16, clubs[q[0]][-1][0]) + (begun[clubs[q[0]][4]] - dt.date(2026, 7, 1)).days * .003 + (clubs[q[0]][5] - 60) * .001))
            for q in v[1:]: q[1] = None
    twice = sum(q[1] is None for q in players); players = [q for q in players if q[1] is not None]; print('stood in two squads:', twice)
    print('known men not found:', sorted(set(FACT['players']) - found))
    # Nigeria: real clubs, invented men with Nigerian names
    ni = nix['Nigeria']; fn, ln = ([k for k, _ in names['Nigeria'][j].most_common()] for j in (0, 1)); r = random.Random(1960); used = set(); pid = -1
    for c, k in enumerate(clubs):
        if LEAGUES[list(LEAGUES)[k[4]]][1] != 'Nigeria': continue
        for q, n in (('GK', 3), ('CB', 4), ('RB', 2), ('LB', 2), ('DM', 2), ('CM', 4), ('AM', 2), ('RW', 2), ('LW', 2), ('ST', 4)):
            for j in range(n):
                while (nm := f'{r.choice(fn)} {r.choice(ln)}') in used: pass
                used.add(nm); age = min(36, max(16.5, r.gauss(23.5, 4))); line = {'GK': 'G', 'CB': 'D', 'RB': 'D', 'LB': 'D', 'ST': 'F', 'RW': 'F', 'LW': 'F'}.get(q, 'M'); n = 38 * min(1, max(0, 1 - j * .3 + r.gauss(0, .1))); o, top = rating(k[5], line, age, [(*season(k[5], k[5], line, 38, n, 0, n * WANT[line], 0), 1.0)], r)
                players.append([c, pid, nm, (now - dt.date(1970, 1, 1)).days - int(age * 365.25), ni, PI[q], [], round(o, 1), round(top, 1), 0, r.randint(170, 192), 0, 0, 0]); pid -= 1
    pool = {n: [[k for k, _ in names[n][0].most_common(260)], [k for k, _ in names[n][1].most_common(420)]] for n in nations if len(names[n][0]) >= 8}
    d = {'made': TODAY, 'positions': POS, 'nations': nations, 'leagues': leagues, 'clubs': clubs, 'players': players, 'fixtures': fixtures, 'names': {str(nix[k]): v for k, v in pool.items()}}
    json.dump(d, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':')); print(len(clubs), 'clubs', len(players), 'players', len(fixtures), 'matches', len(nations), 'nations', 'kits known', seen_kit, os.path.getsize(OUT) // 1024, 'KB')

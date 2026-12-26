"""Puts the cups into the world of the game: the European tables, the rounds that are being played, and the clubs from outside the 32 leagues.
python3 cups.py FETCHDIR(world.py) CUPDIR(cups_fetch.py) world.json"""
import collections, datetime as dt, glob, json, os, random, re, sys
WD, C, FILE = sys.argv[1], sys.argv[2].rstrip('/') + '/', sys.argv[3]; sys.argv = ['x', WD, FILE]; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world as W
J = lambda p: json.load(open(p)) if os.path.exists(p) else {}
D = json.load(open(FILE)); D['leagues'] = [l for l in D['leagues'] if l[3] < 9]; nl = len(D['leagues']); kept = [k for k, c in enumerate(D['clubs']) if c[4] < nl]; assert kept == list(range(len(kept))); D['clubs'] = D['clubs'][:len(kept)]; D['players'] = [p for p in D['players'] if p[0] < len(kept)]
now = dt.date.fromisoformat(D['made']); epoch = dt.date(1970, 1, 1); today = (now - epoch).days; idx = {str(c[0]): k for k, c in enumerate(D['clubs'])}; nix = {n: k for k, n in enumerate(D['nations'])}; land_of = {k: D['leagues'][c[4]][2] for k, c in enumerate(D['clubs'])}
EUROPE = [('uefa.champions', 'Champions League', 1), ('uefa.europa', 'Europa League', 2), ('uefa.europa.conf', 'Conference League', 3)]
HOME = [('eng.fa', 'FA Cup', 'England', 0), ('eng.league_cup', 'League Cup', 'England', 5), ('esp.copa_del_rey', 'Copa del Rey', 'Spain', 0), ('ger.dfb_pokal', 'DFB-Pokal', 'Germany', 0), ('ita.coppa_italia', 'Coppa Italia', 'Italy', 0), ('fra.coupe_de_france', 'Coupe de France', 'France', 0),
        ('ned.cup', 'KNVB Cup', 'Netherlands', 0), ('por.taca.portugal', 'Taça de Portugal', 'Portugal', 0), ('sco.tennents', 'Scottish Cup', 'Scotland', 0)]
# clubs from outside the leagues of the game: country and how strong (a Premier League side has 79, a Scottish one 67)
GUESTS = {'2980': ('Norway', 73.5), '510': ('Norway', 70.5), '620': ('Norway', 69.0), '987': ('Norway', 67.0), '21922': ('Azerbaijan', 68.0), '493': ('Ukraine', 74.5), '494': ('Czechia', 73.5), '433': ('Czechia', 73.0), '11706': ('Czechia', 72.0), '7922': ('Czechia', 67.5), '521': ('Slovakia', 69.0),
          '20024': ('Armenia', 63.5), '597': ('Croatia', 72.0), '489': ('Croatia', 68.5), '622': ('Hungary', 72.5), '13083': ('Israel', 69.0), '11505': ('Poland', 69.5), '2990': ('Poland', 70.5), '490': ('Bulgaria', 68.0), '10834': ('Bulgaria', 67.0), '3362': ('Slovenia', 68.0), '617': ('Cyprus', 68.0), '22281': ('Cyprus', 70.5),
          '21615': ('Portugal', 65.0), '20710': ('Bosnia and Herzegovina', 64.0), '21943': ('Albania', 61.5), '20025': ('Georgia', 62.5), '20703': ('Andorra', 56.0), '2528': ('Kazakhstan', 66.5), '20028': ('Lithuania', 63.0), '8169': ('Finland', 64.5), '17856': ('Gibraltar', 57.0), '2290': ('Serbia', 72.5), '19246': ('Latvia', 65.0), '8089': ('Romania', 69.0)}
SMALL = {'England': 55.5, 'Spain': 60.5, 'Germany': 60.5, 'Italy': 60.0, 'France': 57.0, 'Netherlands': 60.0, 'Portugal': 59.0, 'Scotland': 57.0}
SAY = {'Czech Republic': 'Czechia', 'Türkiye': 'Turkey'}


def events(c):
    out = {}
    for p in sorted(glob.glob(C + f'f_{c}_*.json')):
        for e in J(p).get('events', []): out[e['id']] = e
    return sorted(out.values(), key=lambda e: e['date'])


def sides(e): c = e['competitions'][0]['competitors']; return [next(t for t in c if t['homeAway'] == s) for s in ('home', 'away')]


def game(e):
    """[day, home, away, goals, goals, how (0 ninety minutes, 1 extra time, 2 penalties), penalties, penalties]"""
    h, a = sides(e); done = e['status']['type'].get('completed'); how = {'STATUS_FINAL_AET': 1, 'STATUS_FINAL_PEN': 2}.get(e['status']['type'].get('name'), 0); n = lambda t: int(float(t.get('score') or 0)); s = lambda t: int(t.get('shootoutScore') or 0)
    return [(dt.date.fromisoformat(e['date'][:10]) - epoch).days, idx[h['team']['id']], idx[a['team']['id']], n(h) if done else -1, n(a) if done else -1, how, s(h), s(a)]


def through(e):
    for t in sides(e):
        if t.get('advance') or t.get('winner'): return t['team']['id']


hidden, grounds = {}, {}
def league(land):
    if land not in hidden: hidden[land] = len(D['leagues']); D['leagues'].append(['x.' + re.sub(r'[^a-z]', '', land.lower())[:4], land, land, 9, '08-08', '05-30', 0, 0, {'Norway': .05, 'Ukraine': .10, 'Czechia': .06}.get(land, .03)])
    return hidden[land]


def club(t, land, S, code=None):
    i = t['id']; name = t['displayName']; col = (t.get('color'), t.get('alternateColor')); k, _ = W.strip(name, t.get('shortDisplayName') or '', col); c = idx[i] = len(D['clubs']); land_of[c] = land; r = random.Random(int(i)); short = W.SHORT.get(name, (t.get('shortDisplayName') or name).strip())
    seats = int(round({True: 14000, False: 3500}[code is not None] * 2.7 ** ((S - 66) / 12) / 100) * 100); D['clubs'].append([int(i), name, short, (t.get('abbreviation') or name[:3]).upper(), league(land), round(S, 1), max(800, seats), grounds.get(i, 'Home ground'), W.dressed(k), W.dressed(W.change(k, name, col)), [0] * 7])
    squad = []
    for p in J(f'{C}r_{i}.json').get('athletes', []) if code else []:
        r = random.Random(int(p['id'])); line = (p.get('position') or {}).get('abbreviation') or 'M'; line = line if line in 'GDMF' else 'M'; num = str(p.get('jersey') or ''); cm = round(p['height'] * 2.54) if p.get('height') else 0
        born = (p.get('dateOfBirth') or '')[:10] or str(now - dt.timedelta(int((p.get('age') or r.choice([19, 21, 23, 25, 27, 29])) * 365.25 + r.randint(20, 340)))); age = (now - dt.date.fromisoformat(born)).days / 365.25
        if not 14.5 < age < 45 or int(p['id']) in used: continue
        app, sub, g, s = (W.stat(p, x) for x in ('appearances', 'subIns', 'totalGoals', 'goalAssists')); seen = [(*W.season(S, S, line, 6, app, sub, g, s), 1.6)]; nat = SAY.get(p.get('citizenship'), p.get('citizenship')) or land
        if nat not in nix: nix[nat] = len(D['nations']); D['nations'].append(nat)
        first = W.guess(line, num, cm, r); o, top = W.rating(S, line, age, seen, r); fn, ln = (p.get('firstName') or '').strip(), (p.get('lastName') or '').strip(); used.add(int(p['id']))
        if fn and ln and ' ' not in fn: names[nat][0][fn] += 1
        if ln: names[nat][1][ln] += 1
        squad.append([int(p['id']), p['displayName'], (dt.date.fromisoformat(born) - epoch).days, nix[nat], W.PI[first], [], round(o, 1), round(top, 1), int(num) if num.isdigit() else 0, cm, 0, 0, 0])
    keep = sorted(squad, key=lambda x: -(x[6] + max(0, x[7] - x[6]) * .35)); keep = [x for x in keep if x[4] == 0][:3] + [x for x in keep if x[4]][:25]; have = collections.Counter(x[4] for x in keep)
    # who is missing is invented, with names of the country
    own = nix.get(land); pool = D['names'].get(str(own)) or D['names'].get(str(nix['England'])); r = random.Random(int(i) + 5)
    for q, n in (('GK', 2), ('CB', 4), ('RB', 2), ('LB', 2), ('DM', 2), ('CM', 4), ('AM', 1), ('RW', 1), ('LW', 1), ('ST', 3)):
        for j in range(have[W.PI[q]], n if not code or q in ('GK', 'CB', 'RB', 'LB') else 0):
            global pid; age = min(36, max(16.5, r.gauss(24.5, 4))); line = {'GK': 'G', 'CB': 'D', 'RB': 'D', 'LB': 'D', 'ST': 'F', 'RW': 'F', 'LW': 'F'}.get(q, 'M'); m = 38 * min(1, max(0, 1 - j * .3 + r.gauss(0, .1))); o, top = W.rating(S, line, age, [(*W.season(S, S, line, 38, m, 0, m * W.WANT[line], 0), 1.0)], r)
            keep.append([pid, f'{r.choice(pool[0])} {r.choice(pool[1])}', today - int(age * 365.25), own if own is not None else nix['England'], W.PI[q], [], round(o, 1), round(top, 1), 0, r.randint(172, 191), 0, 0, 0]); pid -= 1
    D['players'] += [[c] + x for x in keep]


if __name__ == '__main__':
    names = collections.defaultdict(lambda: [collections.Counter(), collections.Counter()]); used = {p[1] for p in D['players']}; pid = min(used) - 1; cups = []; ev = {c[0]: events(c[0]) for c in EUROPE + HOME}
    for v in ev.values():
        for e in v:
            n = (e['competitions'][0].get('venue') or {}).get('fullName')
            if n: grounds.setdefault(sides(e)[0]['team']['id'], n)
    team = {t['team']['id']: t['team'] for v in ev.values() for e in v for t in sides(e)}
    for c, *_ in EUROPE:
        for e in ev[c]:
            for t in sides(e):
                i = t['team']['id']
                if i not in idx: club(team[i], *GUESTS[i], c)
    for c, name, rank in EUROPE: g = [game(e)[:5] for e in ev[c]]; cups.append([c, name, '', rank, 'table', g, sorted({x for y in g for x in y[1:3]})]); print(name, len(g), 'matches', len(cups[-1][6]), 'clubs', sum(x[3] < 0 for x in g), 'to come')
    for c, name, land, rank in HOME:
        real = [e for e in ev[c] if not any('TBD' in t['team']['displayName'] or '/' in t['team']['displayName'] and 'Bodo' not in t['team']['displayName'] for t in sides(e))]; slug = lambda e: e['season'].get('slug')
        left = [e for e in real if not e['status']['type'].get('completed')]; now_ = slug(left[0]) if left else slug(real[-1]); part = [e for e in real if slug(e) == now_]
        if left: part = [e for e in part]; still = {t['team']['id'] for e in left for t in sides(e)} | {through(e) for e in part if e['status']['type'].get('completed')} - {None}
        else: still = {through(e) for e in part} - {None}; part = []
        for i in sorted(still | {t['team']['id'] for e in part for t in sides(e)}):
            if i not in idx: club(team[i], land, SMALL[land] + random.Random(int(i)).gauss(0, 1.6))
        g = [game(e) for e in part]; cups.append([c, name, land, rank, now_, g, sorted(idx[i] for i in still)]); print(f'{name:18} {now_:14} {len(g):3} matches, {sum(x[3] < 0 for x in g)} to come, {len(still)} clubs still in, from outside:', [D['clubs'][idx[i]][2] for i in still if D['clubs'][idx[i]][4] >= nl])
    for nat, (f, l) in names.items():
        if len(f) >= 8 and str(nix[nat]) not in D['names']: D['names'][str(nix[nat])] = [[k for k, _ in f.most_common(260)], [k for k, _ in l.most_common(420)]]
    D['cups'] = cups; json.dump(D, open(FILE, 'w'), ensure_ascii=False, separators=(',', ':')); print(len(D['clubs']), 'clubs', len(D['players']), 'players', len(D['leagues']), 'leagues', len(D['nations']), 'nations', os.path.getsize(FILE) // 1024, 'KB')

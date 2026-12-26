"""Puts thirteen more leagues behind the others (the numbers of the old clubs and leagues stay as they are).  python3 more.py MOREDIR(more_fetch.py) world.json"""
import collections, datetime as dt, glob, json, math, os, random, sys
WD, FILE = sys.argv[1].rstrip('/'), sys.argv[2]; sys.argv = ['x', WD, FILE]; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world as W
# name, country, level, average first team, first and last weekend, up, down, money (Premier League = 1), spring to autumn
NEW = {'bra.1': ('Série A', 'Brazil', 1, 72.6, '01-28', '12-02', 0, 4, .22, 1), 'bra.2': ('Série B', 'Brazil', 2, 65.4, '03-20', '11-28', 4, 0, .05, 1), 'nor.1': ('Eliteserien', 'Norway', 1, 66.2, '03-13', '12-05', 0, 0, .05, 1), 'rus.1': ('Premier League', 'Russia', 1, 71.0, '07-24', '05-29', 0, 0, .17, 0),
       'col.1': ('Primera A', 'Colombia', 1, 66.0, '01-20', '11-28', 0, 0, .04, 1), 'chi.1': ('Primera División', 'Chile', 1, 65.4, '01-30', '12-05', 0, 0, .045, 1), 'uru.1': ('Primera División', 'Uruguay', 1, 64.6, '02-06', '11-28', 0, 0, .03, 1), 'ecu.1': ('LigaPro', 'Ecuador', 1, 65.2, '02-20', '12-05', 0, 0, .03, 1),
       'par.1': ('Primera División', 'Paraguay', 1, 64.6, '01-23', '11-28', 0, 0, .025, 1), 'per.1': ('Liga 1', 'Peru', 1, 62.8, '02-06', '11-28', 0, 0, .025, 1), 'ned.2': ('Eerste Divisie', 'Netherlands', 2, 62.6, '08-07', '05-08', 2, 0, .03, 0), 'sco.2': ('Championship', 'Scotland', 2, 60.0, '08-01', '05-01', 1, 0, .02, 0),
       'eng.5': ('National League', 'England', 5, 55.6, '08-08', '05-01', 2, 0, .012, 0)}
CHANGE = {'eng.3': (3, 4), 'eng.4': (4, 2), 'ned.1': (0, 2), 'sco.1': (0, 1)}      # up and down of the leagues that are there already
LEVEL = {'Flamengo': 78.6, 'Palmeiras': 78.4, 'Cruzeiro': 75.6, 'Botafogo': 75, 'Fluminense': 74.6, 'Atlético-MG': 74.4, 'Bahia': 74.6, 'São Paulo': 74.2, 'Corinthians': 74.2, 'Internacional': 73.6, 'Grêmio': 73.6, 'Santos': 73.2, 'Vasco da Gama': 73.2, 'Zenit St Petersburg': 76, 'Krasnodar': 75.4, 'Spartak Moscow': 74.6, 'CSKA Moscow': 74.2, 'Lokomotiv Moscow': 73.6, 'Dinamo Moscow': 73.6,
         'Atlético Nacional': 70, 'Millonarios': 69, 'Atlético Junior': 69.6, 'América de Cali': 69, 'Independiente Medellín': 69, 'Deportes Tolima': 68.6, 'Colo Colo': 70, 'Universidad de Chile': 69.6, 'Universidad Católica': 69, 'Peñarol': 70.6, 'Nacional': 70.6, 'LDU Quito': 70.6, 'Independiente del Valle': 71.4, 'Barcelona SC': 69.4, 'Club Olimpia': 69, 'Cerro Porteño': 69.6, 'Libertad': 68.6, 'Universitario': 69, 'Alianza Lima': 68.4, 'Sporting Cristal': 68}
SAY = {'Czech Republic': 'Czechia', 'Türkiye': 'Turkey'}
D = json.load(open(FILE)); assert not any(l[0] in NEW for l in D['leagues']), 'they are in it already'
now = dt.date.fromisoformat(D['made']); epoch = dt.date(1970, 1, 1); idx = {str(c[0]): k for k, c in enumerate(D['clubs'])}; nix = {n: k for k, n in enumerate(D['nations'])}; used = {p[1] for p in D['players']}; pid = min(used) - 1; pos = W.positions(); where, crowd = W.venue_facts()
for l in D['leagues']:
    if l[0] in CHANGE: l[6:8] = CHANGE[l[0]]
names = collections.defaultdict(lambda: [collections.Counter(), collections.Counter()]); squads, fixtures = {}, []
for l, (nm, land, level, base, start, end, up, down, rich, spring) in NEW.items():
    li = len(D['leagues']); D['leagues'].append([l, nm, land, level, start, end, up, down, rich]); teams = [x['team'] for x in W.J(f'{W.W}t_{l}.json')['sports'][0]['leagues'][0]['teams']]; this, last = W.rows(W.J(f'{W.W}s_{l}.json')), W.rows(W.J(f'{W.W}l_{l}.json')); T = []
    for t in teams:
        gd = lambda x: ((x[4] - x[5]) / x[0] * .75 + (x[6] / x[0] - 1.36) * .55) if x and x[0] else 0
        a, b = this.get(t['id'], [0] * 7), last.get(t['id']); na, nb = a[0], min(38, b[0]) * .55 if b else 0; T.append((t, a, (gd(a) * na + gd(b) * nb) / (na + nb + 7) if na + nb else 0))
    for t, a, q in T:
        i, name = t['id'], t['displayName']; S = LEVEL.get(name, base + 9.5 * math.tanh(q * 7 / 9.5)); col = (t.get('color'), t.get('alternateColor')); v = where[i].most_common(1)
        if land == 'Colombia': a = [0] * 7                                     # the page shows only the last eight
        if i in idx:                                                           # a guest of the cups who now has his league
            c = idx[i]; k = D['clubs'][c]; real = any(p[0] == c and p[1] > 0 for p in D['players']); k[4] = li; k[10] = a
            if v: k[7] = v[0][0]
            if real: continue
            D['players'] = [p for p in D['players'] if p[0] != c]; k[5] = round(S, 1)
        else:
            k, _ = W.strip(name, t.get('shortDisplayName') or '', col); c = idx[i] = len(D['clubs']); seats = max(int(crowd[i] * 1.02), int({1: 11000, 2: 6000, 5: 2600}[level] * (1.9 if land == 'Brazil' else 1) * math.exp((S - base) / 11)))
            D['clubs'].append([int(i), name, W.SHORT.get(name, (t.get('shortDisplayName') or name).strip()), (t.get('abbreviation') or name[:3]).upper(), li, round(S, 1), int(round(seats / 100) * 100), v[0][0] if v else 'Home ground', W.dressed(k), W.dressed(W.change(k, name, col)), a])
        squads[c] = []; played = W.line_games(a, l, i) if False else 0; men = next((m for q in ('', '2026', '2025') for m in [W.J(f'{W.W}r_{l}_{i}_{q}.json').get('athletes')] if m), [])
        played = max([a[0]] + [W.stat(p, 'appearances') for p in men] or [1]) or 1
        for p in men:
            r = random.Random(int(p['id'])); line = (p.get('position') or {}).get('abbreviation') or 'M'; line = line if line in 'GDMF' else 'M'; num = str(p.get('jersey') or ''); cm = round(p['height'] * 2.54) if p.get('height') else 0
            born = (p.get('dateOfBirth') or '')[:10] or str(now - dt.timedelta(int((p.get('age') or r.choice([19, 21, 23, 25, 27, 29])) * 365.25 + r.randint(20, 340)))); age = (now - dt.date.fromisoformat(born)).days / 365.25
            if not 14.5 < age < 45 or int(p['id']) in used: continue
            app, sub, g, s = (W.stat(p, x) for x in ('appearances', 'subIns', 'totalGoals', 'goalAssists')); nat = SAY.get(p.get('citizenship'), p.get('citizenship')) or land
            if nat not in nix: nix[nat] = len(D['nations']); D['nations'].append(nat)
            q = pos[p['id']]; first = q.most_common(1)[0][0] if q else W.guess(line, num, cm, r)
            if (first == 'GK') != (line == 'G'): first = W.guess(line, num, cm, r)
            also = [x for x, _ in q.most_common(3)[1:] if x != 'GK' and first != 'GK']; o, top = W.rating(S, line, age, [(*W.season(S, base, line, played, app, sub, g, s), 1.2)], r); fn, ln = (p.get('firstName') or '').strip(), (p.get('lastName') or '').strip()
            if fn and ln and ' ' not in fn: names[nat][0][fn] += 1
            if ln: names[nat][1][ln] += 1
            squads[c].append([int(p['id']), p['displayName'], (dt.date.fromisoformat(born) - epoch).days, nix[nat], W.PI[first], [W.PI[x] for x in also], round(o, 1), round(top, 1), int(num) if num.isdigit() else 0, cm, *((0, 0, 0) if spring else (int(app), int(g), int(s))), app])
    ev = {}
    for p in glob.glob(f'{W.W}f_{l}_*.json'):
        for e in W.J(p).get('events', []):
            h, w = (next(t['team']['id'] for t in e['competitions'][0]['competitors'] if t['homeAway'] == s) for s in ('home', 'away'))
            if not spring and e['date'][:10] >= D['made'] and not e['status']['type'].get('completed') and h in idx and w in idx: ev[e['id']] = [li, (dt.date.fromisoformat(e['date'][:10]) - epoch).days, idx[h], idx[w]]
    D['fixtures'] += sorted(ev.values(), key=lambda x: x[1]); mine = [c for c in D['clubs'] if c[4] == li]; print(f"{l} {len(mine)} clubs, best {sorted([(c[5], c[2]) for c in mine], reverse=True)[:3]}, weakest {min((c[5], c[2]) for c in mine)}, {len(ev)} matches to come, table played {max(c[10][0] for c in mine)}")
# a man in two lists belongs where he has played more
best = {}
for c, v in squads.items():
    for x in v:
        if x[0] not in best or x[-1] > best[x[0]][1]: best[x[0]] = (c, x[-1])
bare = 0
for c, v in squads.items():
    k = D['clubs'][c]; land = D['leagues'][k[4]][2]; S = k[5]; keep = sorted((x[:-1] for x in v if best[x[0]][0] == c), key=lambda x: -(x[6] + max(0, x[7] - x[6]) * .35)); keep = [x for x in keep if x[4] == 0][:3] + [x for x in keep if x[4]][:26]; have = collections.Counter(x[4] for x in keep); r = random.Random(k[0] + 5); own = nix[land]; pool = D['names'].get(str(own)) or [[n for n, _ in names[land][j].most_common(260)] for j in (0, 1)]
    for q, n in (('GK', 2), ('CB', 3), ('RB', 1), ('LB', 1), ('DM', 1), ('CM', 2), ('ST', 2)):    # who is missing is invented, with a name of the country
        for j in range(have[W.PI[q]], n):
            age = min(34, max(17, r.gauss(23, 3))); line = {'GK': 'G', 'CB': 'D', 'RB': 'D', 'LB': 'D', 'ST': 'F'}.get(q, 'M'); o, top = W.rating(S, line, age, [(*W.season(S, S, line, 38, 12, 0, 1, 0), 1.0)], r); bare += 1
            keep.append([pid, f'{r.choice(pool[0])} {r.choice(pool[1])}', (now - epoch).days - int(age * 365.25), own, W.PI[q], [], round(o, 1), round(top, 1), 0, r.randint(172, 191), 0, 0, 0]); pid -= 1
    D['players'] += [[c] + x for x in keep]
for nat, (f, l) in names.items():
    if len(f) >= 8 and str(nix[nat]) not in D['names']: D['names'][str(nix[nat])] = [[k for k, _ in f.most_common(260)], [k for k, _ in l.most_common(420)]]
json.dump(D, open(FILE, 'w'), ensure_ascii=False, separators=(',', ':')); play = [l for l in D['leagues'] if l[3] < 9]; inn = [c for c in D['clubs'] if D['leagues'][c[4]][3] < 9]
print(len(play), 'leagues', len(inn), 'clubs in them', len(D['players']), 'players', bare, 'invented to fill gaps', 'smallest squad', min(collections.Counter(p[0] for p in D['players']).values()), os.path.getsize(FILE) // 1024, 'KB')

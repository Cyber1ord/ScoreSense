"""How strong is every club, on one scale? A least-squares fit over all results of the last 20 months; cups and European nights tie the leagues together."""
import datetime as dt, json, sqlite3, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import lsqr
sys.path.insert(0, '/home/claude/sports-prediction-app')
from scoresense.elo import Names
d = sqlite3.connect('/tmp/sim_wk.db'); now = dt.date(2026, 12, 25)
CODE = {'E0': 'eng.1', 'E1': 'eng.2', 'E2': 'eng.3', 'E3': 'eng.4', 'SP1': 'esp.1', 'SP2': 'esp.2', 'D1': 'ger.1', 'D2': 'ger.2', 'I1': 'ita.1', 'I2': 'ita.2', 'F1': 'fra.1', 'F2': 'fra.2', 'N1': 'ned.1', 'P1': 'por.1', 'SC0': 'sco.1', 'B1': 'bel.1', 'T1': 'tur.1', 'G1': 'gre.1'}
rows = [(x, 'EC' if l == 'EC' else l, h, a, hg, ag) for x, l, h, a, hg, ag in d.execute("select date,league,home,away,hg,ag from matches where hg is not null and date>='2025-04-15' and league not in ('EX:fifa.friendly','EX:uefa.nations','EX:club.friendly')")]
names = Names({x for r in rows if not r[1].startswith('EX:') for x in r[2:4]})
rows += [(x, 'cup', h, a, hg, ag) for x, h, a, hg, ag in d.execute("select date,home,away,hg,ag from cup_games where hg is not null")]
seen, G = set(), []
for x, l, h, a, hg, ag in rows:
    h, a = names.canon(h), names.canon(a); k = (h, a, x[:7])
    if k in seen: continue
    seen.add(k); G.append((h, a, hg, ag, 0.5 ** ((now - dt.date.fromisoformat(x)).days / 210), l))
T = {t: i for i, t in enumerate(sorted({x for g in G for x in g[:2]}))}; n = len(T); R, C, V, Y = [], [], [], []
def eq(terms, y, w):
    r = len(Y); [(R.append(r), C.append(c), V.append(v * w)) for c, v in terms]; Y.append(y * w)
for h, a, hg, ag, w, l in G:
    m = max(-3.5, min(3.5, hg - ag)); eq([(T[h], 1), (T[a], -1), (n, 1)], m, w ** .5)
lg = {}                                                                       # which league a club belongs to: where it played last
for x, l, h, a, *_ in sorted(rows): 
    if l != 'cup' and (not l.startswith('EX:') or l.count('.') == 1 and l[-1].isdigit()): lg[names.canon(h)] = lg[names.canon(a)] = l
L = {l: i for i, l in enumerate(sorted(set(lg.values())))}
for t, i in T.items():
    if t in lg: eq([(i, 1), (n + 1 + L[lg[t]], -1)], 0, 1.6)                  # a club without much evidence is an average club of its league
    else: eq([(i, 1)], -1.5, 1.0)
for l, i in L.items(): eq([(n + 1 + i, 1)], 0, .15)
s = lsqr(coo_matrix((V, (R, C)), shape=(len(Y), n + 1 + len(L))).tocsr(), np.array(Y), iter_lim=4000)[0]
print(len(G), 'matches', n, 'clubs, home', round(s[n], 2)); print({k: round(s[n + 1 + i], 2) for k, i in L.items() if k in CODE or k in ('EX:aut.1', 'EX:sui.1', 'EX:den.1', 'EX:swe.1')})
top = sorted(T, key=lambda t: -s[T[t]])[:40]; print([(t, round(s[T[t]], 2)) for t in top])
W = '/tmp/mgr/world/'; out = {}; miss = []
for code in [x.split('_')[1][:-5] for x in __import__('os').listdir(W) if x.startswith('t_')]:
    for t in json.load(open(f'{W}t_{code}.json'))['sports'][0]['leagues'][0]['teams']:
        t = t['team']; c = next((names.canon(x) for x in (t['displayName'], t.get('shortDisplayName') or '', t.get('name') or '') if names.canon(x) in T), None)
        if c: out[t['id']] = round(float(s[T[c]]), 3)
        else: miss.append((code, t['displayName']))
json.dump(out, open('/tmp/mgr/strength.json', 'w')); print(len(out), 'found', len(miss), 'not', miss)

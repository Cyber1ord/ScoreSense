"""last season's squads: the same pages with ?season=2025"""
import concurrent.futures as cf, json, os, sys, time
sys.argv = ['x', '/tmp/mgr/world']; sys.path.insert(0, '/home/claude/sports-prediction-app/manager/tools')
from fetch import get, S, LEAGUES
t0 = time.time(); ex = cf.ThreadPoolExecutor(6); n = 0
def slim(lg, i):
    p = f'/tmp/mgr/world/p_{lg}_{i}.json'
    if os.path.exists(p): return 0
    d = get(f'{S}{lg}/teams/{i}/roster?season=2025', f'x_{lg}_{i}'); out = {}
    for a in d.get('athletes', []) if isinstance(d.get('athletes'), list) else []:
        s = {x['name']: x.get('value') for c in ((a.get('statistics') or {}).get('splits') or {}).get('categories', []) for x in c['stats']}
        if s.get('appearances'): out[a['id']] = [int(s.get('appearances') or 0), int(s.get('subIns') or 0), int(s.get('totalGoals') or 0), int(s.get('goalAssists') or 0)]
    json.dump(out, open(p, 'w')); return len(out)
for lg in LEAGUES:
    T = json.load(open(f'/tmp/mgr/world/t_{lg}.json')); ids = [t['team']['id'] for t in T['sports'][0]['leagues'][0]['teams']]
    L = json.load(open(f'/tmp/mgr/world/l_{lg}.json')); ids = sorted(set(ids) | {e['team']['id'] for c in L.get('children') or [] for e in c.get('standings', {}).get('entries', [])})
    k = sum(ex.map(lambda i: slim(lg, i), ids)); n += k; print(lg, len(ids), 'clubs', k, 'men with matches', f'{time.time() - t0:.0f} s', flush=True)
print(n)

"""Thirteen more leagues from the same open pages as fetch.py.  python3 more_fetch.py OUTDIR"""
import concurrent.futures as cf, sys
import fetch as F
LEAGUES = 'bra.1 bra.2 nor.1 rus.1 col.1 chi.1 uru.1 per.1 ecu.1 par.1 ned.2 sco.2 eng.5'.split()
if __name__ == '__main__':
    ex = cf.ThreadPoolExecutor(6)
    for l in LEAGUES:
        st = F.get(F.T + l + '/standings', 's_' + l); F.get(F.T + l + '/standings?season=2025', 'l_' + l); teams = F.get(F.S + l + '/teams?limit=100', 't_' + l)
        ids = {t['team']['id'] for t in teams.get('sports', [{}])[0].get('leagues', [{}])[0].get('teams', [])} | {e['team']['id'] for c in st.get('children') or [] for e in (c.get('standings') or {}).get('entries', [])}
        def squad(i):
            for q in ('', '?season=2026', '?season=2025'):
                if F.get(f'{F.S}{l}/teams/{i}/roster{q}', f'r_{l}_{i}_{q[-4:]}').get('athletes'): return 1
            return 0
        ok = sum(ex.map(squad, sorted(ids)))
        ev = [e for m in ex.map(lambda m: F.get(f'{F.S}{l}/scoreboard?dates={m}&limit=400', f'f_{l}_{m}').get('events', []), ['202609', '202610', '202611', '202612', '202701', '202702', '202703', '202704', '202705', '202706']) for e in m]
        done = sorted((e for e in ev if e['status']['type'].get('completed')), key=lambda e: e['date'], reverse=True); seen, pick = {}, []
        for e in done:
            c = [t['team']['id'] for t in e['competitions'][0]['competitors']]
            if min(seen.get(k, 0) for k in c) < 3: pick.append(e['id']); [seen.__setitem__(k, seen.get(k, 0) + 1) for k in c]
        list(ex.map(lambda i: F.summary(l, i), pick)); print(l, len(ids), 'clubs', ok, 'squads', len(ev), 'matches', len(done), 'played', len(pick), 'line-ups', flush=True)

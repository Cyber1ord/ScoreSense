"""The cups of Africa and South America from the same open pages: rounds, and the squads of the clubs that play in no league of the game.
python3 continents_fetch.py OUTDIR"""
import concurrent.futures as cf, os, sys
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
from fetch import get, S
MONTHS = ['202609', '202610', '202611', '202612', '202701', '202702', '202703', '202704', '202705']
EXTRA = {'caf.champions': ['22077', '19417', '19220'], 'bol.1': ['2681', '19425'], 'ven.1': ['6037', '13481']}
if __name__ == '__main__':
    ex = cf.ThreadPoolExecutor(6)
    for c in ['caf.champions', 'caf.confed', 'conmebol.libertadores', 'conmebol.sudamericana']:
        ids = {t['team']['id'] for d in ex.map(lambda m: get(f'{S}{c}/scoreboard?dates={m}&limit=400', f'f_{c}_{m}'), MONTHS) for e in d.get('events', []) for t in e['competitions'][0]['competitors']}
        print(c, len(ids), sum(1 for d in ex.map(lambda i: get(f'{S}{c}/teams/{i}/roster', f'r_{i}'), sorted(ids)) if len(d.get('athletes', [])) > 13), 'with a squad')
    for c, l in EXTRA.items():
        for i in l: print(i, len(get(f'{S}{c}/teams/{i}/roster', f'r_{i}').get('athletes', []))); get(f'{S}{c}/teams/{i}', f'team_{i}')

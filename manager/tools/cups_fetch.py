"""The cups of this season from the same open pages as fetch.py: rounds, European tables, and the squads of the clubs that play in no league of the game.
python3 cups_fetch.py OUTDIR world.json"""
import concurrent.futures as cf, glob, json, sys
OUT, WORLD = sys.argv[1], sys.argv[2]; sys.argv = ['x', OUT]
from fetch import get, S, T
EUROPE = 'uefa.champions uefa.europa uefa.europa.conf'.split()
HOME = 'eng.fa eng.league_cup esp.copa_del_rey ger.dfb_pokal ita.coppa_italia fra.coupe_de_france ned.cup por.taca.portugal sco.tennents'.split()
MONTHS = ['202608', '202609', '202610', '202611', '202612', '202701', '202702', '202703', '202704', '202705', '202706']
if __name__ == '__main__':
    ex = cf.ThreadPoolExecutor(6); have = {str(c[0]) for c in json.load(open(WORLD))['clubs']}
    for c in EUROPE + HOME:
        get(T + c + '/standings', 's_' + c); ev = [e for d in ex.map(lambda m: get(f'{S}{c}/scoreboard?dates={m}&limit=400', f'f_{c}_{m}'), MONTHS) for e in d.get('events', [])]
        if c in EUROPE:
            new = sorted({t['team']['id'] for e in ev for t in e['competitions'][0]['competitors']} - have); got = list(ex.map(lambda i: len(get(f'{S}{c}/teams/{i}/roster', f'r_{i}').get('athletes', [])), new)); print(c, len(ev), 'matches', len(new), 'guests, squads', got)
        else: print(c, len(ev), 'matches')

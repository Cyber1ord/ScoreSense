"""Fetches today's football world from ESPN's open pages: clubs, squads, tables, matches to come and the line-ups of the last matches.
Run once on the computer, not by the app:  python3 fetch.py OUTDIR"""
import concurrent.futures as cf, datetime as dt, json, os, sys, time, urllib.request
OUT = sys.argv[1]; S = 'https://site.api.espn.com/apis/site/v2/sports/soccer/'; T = 'https://site.api.espn.com/apis/v2/sports/soccer/'
LEAGUES = 'eng.1 eng.2 eng.3 eng.4 esp.1 esp.2 ger.1 ger.2 ita.1 ita.2 fra.1 fra.2 ned.1 por.1 sco.1 bel.1 tur.1 gre.1 rsa.1 usa.1 mex.1 arg.1 ksa.1 den.1 swe.1 aut.1 sui.1 aus.1 jpn.1 chn.1 ind.1 nga.1'.split()


def get(url, name):
    p = f'{OUT}/{name}.json'
    if os.path.exists(p): return json.load(open(p))
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Encoding': 'identity'}), timeout=40) as r: d = json.load(r)
            json.dump(d, open(p, 'w')); return d
        except Exception as e:
            code = getattr(e, 'code', None)
            if code in (400, 404): json.dump({}, open(p, 'w')); return {}
            time.sleep(1.5 * (k + 1)); err = e
    print('   gave up', name, err); return {}


def slim(d):
    """of a match only who stood where"""
    out = []
    for r in d.get('rosters', []):
        out.append({'team': (r.get('team') or {}).get('id'), 'formation': r.get('formation'), 'men': [[(p.get('athlete') or {}).get('id'), (p.get('position') or {}).get('abbreviation'), bool(p.get('starter')), p.get('formationPlace')] for p in r.get('roster', [])]})
    v = (d.get('gameInfo') or {}).get('venue') or {}
    return {'rosters': out, 'venue': [v.get('fullName'), v.get('capacity'), (v.get('address') or {}).get('city')], 'crowd': (d.get('gameInfo') or {}).get('attendance')}


def summary(lg, i):
    p = f'{OUT}/m_{i}.json'
    if os.path.exists(p): return
    try:
        with urllib.request.urlopen(urllib.request.Request(f'{S}{lg}/summary?event={i}', headers={'User-Agent': 'Mozilla/5.0'}), timeout=40) as r: json.dump(slim(json.load(r)), open(p, 'w'))
    except Exception as e: print('   no line-up', lg, i, str(e)[:60])


if __name__ == '__main__':
    t0 = time.time(); today = dt.date.today(); ex = cf.ThreadPoolExecutor(6)
    for lg in LEAGUES:
        st = get(T + lg + '/standings', 's_' + lg); teams = get(S + lg + '/teams?limit=100', 't_' + lg)
        ids = [t['team']['id'] for t in teams.get('sports', [{}])[0].get('leagues', [{}])[0].get('teams', [])]
        list(ex.map(lambda i: get(f'{S}{lg}/teams/{i}/roster', f'r_{lg}_{i}'), ids))
        month = lambda k: (lambda n: f'{n // 12}{n % 12 + 1:02d}')(today.year * 12 + today.month - 1 + k)                 # the page takes whole months, no spans of days
        ev = [e for m in ex.map(lambda k: get(f'{S}{lg}/scoreboard?dates={month(k)}&limit=400', f'f_{lg}_{month(k)}').get('events', []), range(0, 7)) for e in m if e['date'][:10] >= str(today)]
        past = [e for k in (-2, -1, 0) for e in get(f'{S}{lg}/scoreboard?dates={month(k)}&limit=400', f'f_{lg}_{month(k)}').get('events', [])]
        done = [e for e in past if ((e.get('status') or {}).get('type') or {}).get('completed')]; done.sort(key=lambda e: e['date'], reverse=True); seen, pick = {}, []
        for e in done:
            c = [t['team']['id'] for t in e['competitions'][0]['competitors']]
            if min(seen.get(k, 0) for k in c) < 3: pick.append(e['id']); [seen.__setitem__(k, seen.get(k, 0) + 1) for k in c]
        list(ex.map(lambda i: summary(lg, i), pick))
        print(f'{lg} {len(ids)} clubs, {len(ev)} matches to come, {len(done)} played lately, {len(pick)} line-ups, {time.time() - t0:.0f} s', flush=True)

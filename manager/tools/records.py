"""From the open pages of four seasons to what the record says about a man: cards, years at his club, how he did after a move. Also which foot, from left.txt and facts.txt.
Run once on the computer, not by the app:  python3 records.py DIR_WITH_ROSTERS
Writes data/records.bin: how many, their ids, and one byte for each: bits 0-1 calm, 2-3 loyal, 4-5 adaptable (0 nobody knows, 1 little, 2 normal, 3 much), 6-7 foot (0 nobody knows, 1 right, 2 left)."""
import collections, json, os, struct, sys, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'; DIR = sys.argv[1]
W = json.load(open(HERE + '../data/world.json')); YEARS = (2023, 2024, 2025, 2026)
plain = lambda s: ''.join(c for c in unicodedata.normalize('NFD', s.replace('ø', 'o').replace('Ø', 'O')) if not unicodedata.combining(c)).lower().strip()
seen = collections.defaultdict(dict)                                         # man: {year: [(club, league, matches, yellow, red)]}
for f in os.listdir(DIR):
    lg, club, y = f[:-5].rsplit('_', 2)
    for i, app, yel, red, foul, sub in json.load(open(DIR + '/' + f)): seen[i].setdefault(int(y), []).append((int(club), lg, app, yel, red))
line = lambda q: 'G' if q == 0 else 'D' if q in (1, 2, 3) else 'M' if q in (4, 5, 6) else 'F'
men = {p[1]: p for p in W['players'] if p[1] > 0}
cards, apps = collections.Counter(), collections.Counter()
total = {}
for i, p in men.items():
    rows = [r for y in seen.get(i, {}).values() for r in y]; a = sum(r[2] for r in rows); c = sum(r[3] + 3 * r[4] for r in rows); total[i] = (a, c); cards[line(p[5])] += c; apps[line(p[5])] += a
mean = {k: cards[k] / max(1, apps[k]) for k in apps}; print('cards a match', {k: round(v, 3) for k, v in mean.items()})
left = {plain(x) for x in open(HERE + 'left.txt') if x.strip() and x[0] != '#'}
part, right = '', set()
for x in open(HERE + 'facts.txt'):
    x = x.strip()
    if x.startswith('['): part = x.split()[0]
    elif x and x[0] != '#' and part == '[players]':
        q = x.split('|')
        if not set(q[2].split() if len(q) > 2 else []) & {'LB', 'LW'}: right.add(plain(q[0]))
out, n = [], collections.Counter()
for i, p in men.items():
    b = 0; a, c = total[i]; m = mean[line(p[5])]
    if a >= 25 and p[5]:
        r = (c + 15 * m) / (a + 15) / m; v = 3 if r < .62 else 1 if r > 1.45 else 2; b |= v; n['calm', v] += 1
    s = seen.get(i, {}); club = W['clubs'][p[0]][0]; now = 2026 - (1970 + p[3] // 365.25)
    got = [max(s[y], key=lambda r: r[2])[0] for y in YEARS if y in s]
    if len(got) >= 3 and now >= 22:
        v = 3 if len(got) == 4 and set(got) == {club} else 1 if len(set(got)) >= 3 else 2; b |= v << 2; n['loyal', v] += 1
    best = []
    for y in YEARS[1:3]:                                                     # his first whole season at another club
        if y in s and y - 1 in s:
            x, z = max(s[y], key=lambda r: r[2]), {r[0] for r in s[y - 1]}
            if x[0] not in z: best.append(x[2])
    if best: k = sum(best) / len(best); v = 3 if k >= 26 else 1 if k < 9 else 2; b |= v << 4; n['adapt', v] += 1
    if plain(p[2]) in left: b |= 2 << 6; n['left', 1] += 1
    elif plain(p[2]) in right: b |= 1 << 6; n['right', 1] += 1
    if b: out.append((i, b))
out.sort(); open(HERE + '../data/records.bin', 'wb').write(struct.pack('<I', len(out)) + b''.join(struct.pack('<i', i) for i, _ in out) + bytes(b for _, b in out))
print(len(men), 'men', len(out), 'with a record', sorted(n.items()))

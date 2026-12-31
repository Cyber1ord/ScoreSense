"""tools/rivals.txt -> data/rivals.json: [number of a club, number of the other, how much, name]. python3 make_rivals.py"""
import json, os
H = os.path.dirname(os.path.abspath(__file__)); W = json.load(open(H + '/../data/world.json')); by = {}
for c in W['clubs']: by.setdefault(c[1], []).append(c)
out, bad = [], []
for line in open(H + '/rivals.txt', encoding='utf8'):
    line = line.strip()
    if not line or line[0] == '#': continue
    a, b, much, name = line.split('|')
    if a not in by or b not in by: bad += [x for x in (a, b) if x not in by]; continue
    best = min(((x, y) for x in by[a] for y in by[b]), key=lambda q: abs(q[0][4] - q[1][4]))   # two clubs of one name: the pair of one country
    out.append([best[0][0], best[1][0], int(much), name])
json.dump(out, open(H + '/../data/rivals.json', 'w'), ensure_ascii=False, separators=(',', ':')); print(len(out), 'pairs; not in the world:', sorted(set(bad)))

"""tools/looks.txt -> data/looks.json: the number of a man and how he looks. python3 make_looks.py"""
import json, os
H = os.path.dirname(os.path.abspath(__file__)); W = json.load(open(H + '/../data/world.json')); by = {}
for x in W['players']: by.setdefault(x[2], []).append(x)
out, bad = {}, []
for line in open(H + '/looks.txt', encoding='utf8'):
    line = line.strip()
    if not line or line[0] == '#': continue
    who, code, *face = line.split('|'); name, _, club = who.partition('/'); some = by.get(name, [])
    if club: some = [x for x in some if W['clubs'][x[0]][1] == club]
    if not some: bad.append(who); continue
    m = max(some, key=lambda x: x[7]); assert code[0] in '0123456' and code[1] in 'blnkr' and code[-1] in '012345', line
    out[str(m[1])] = code + (','.join([''] + face[0].split()) if face else '')
json.dump(out, open(H + '/../data/looks.json', 'w'), separators=(',', ':')); print(len(out), 'men;', 'not found:', bad)

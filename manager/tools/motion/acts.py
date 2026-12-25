# single moments for pictures: name -> hips, turns from joint to joint
from runner import pose as runpose
from base import *
import json
S = np.load(HERE + '/styles.npy', allow_pickle=True); out = {}
def moment(n, f, face=None):
    P, Q = get(n); X = fk(P, Q); i = int(f); y = heading(P, Q)[i]; L = local(Q[i:i+1])[0]; L[0] = qmul(yawq(-y)[None], Q[i:i+1, 0])[0]; return [0, float(P[i, 1]), 0], L
h, q = runpose(S[0], 8.4, .235); out['sprint'] = (h, q); h, q = runpose(S[3], 7.5, .20); out['sprint2'] = (h, q); h, q = runpose(S[1], 4.6, .40); out['dribble'] = (h, q); h, q = runpose(S[4], 5.5, .70); out['run'] = (h, q)
P, Q = get('11_01'); X = fk(P, Q); t = int((np.linalg.norm(np.gradient(X, axis=0), axis=2) * 30)[:, 20].argmax())
out['back'] = moment('11_01', t - 4); out['shot'] = moment('11_01', t + 4); out['hit'] = moment('11_01', t)
P, Q = get('10_01'); X = fk(P, Q); t = int((np.linalg.norm(np.gradient(X, axis=0), axis=2) * 30)[:, 20].argmax()); out['pass'] = moment('10_01', t + 2)
out['crouch'] = moment('78_27', 66)
for n in ('16_03', '118_01', '143_06', '16_04'):
    P, Q = get(n); out['jump_' + n] = moment(n, int(P[:, 1].argmax())); print(n, P[:, 1].max().round(2))
P, Q = get('127_25'); out['leap'] = moment('127_25', int(P[:, 1].argmax()))
json.dump({k: [list(map(float, h)), [[float(x) for x in r] for r in q]] for k, (h, q) in out.items()}, open('/tmp/gd/mk/acts.json', 'w')); 
show([[(0, .8 + 1.35 * i, 0, h, q, None) for i, (h, q) in enumerate(out.values())]], '/tmp/gd/c7.png', wide=1.35 * len(out) + .4, size=(2200, None), high=2.6)
print(list(out))

# kicks out of a real run: the run goes on, and the kicking leg, hips, back and arms come from the recorded kicks
from runner import *
STY = np.load(HERE + '/styles.npy', allow_pickle=True); REC = {}
def rec(n):
    """a recorded kick with the right foot, turned so that the foot goes through the ball straight ahead"""
    if n in REC: return REC[n]
    P, Q = get(n); X = fk(P, Q); v = np.linalg.norm(np.gradient(X, axis=0), axis=2) * 30; t = int(v[:, 20].argmax()); toe = np.gradient(X[:, 21], axis=0) * 30
    d = toe[t] + toe[t - 1]; r = yawq(np.array(-np.arctan2(d[0], d[2]))); Q2 = smooth_signs(qmul(np.tile(r, Q.shape[:2] + (1,)), Q)); REC[n] = dict(W=Q2, L=smooth_signs(local(Q2)), t=t, n=len(P)); return REC[n]
def sat(q, t):
    i = int(np.clip(np.floor(t), 0, len(q) - 2)); return slerp(q[i], q[i + 1], np.clip(t - i, 0, 1))
def power(a, b, g):
    """from a towards b, g times the way (more than 1 = beyond)"""
    d = qmul(qinv(a), b); d = np.where(d[..., :1] < 0, -d, d); s = np.linalg.norm(d[..., 1:], axis=-1, keepdims=True); an = 2 * np.arctan2(s, d[..., :1]) * g; ax = d[..., 1:] / np.maximum(s, 1e-6); return norm(qmul(a, np.concatenate([np.cos(an / 2), np.sin(an / 2) * ax], -1)))
def kick(style, v, delta, kind='pass', src='10_03', T=(-.64, .62), fps=30, sub=4):
    """a right-footed kick in a run of v m/s; the ball leaves `delta` degrees to his left"""
    S = STY[style]; k = rec(src); drive = kind != 'pass'; hz = fps * sub; t = np.arange(int(round(T[0] * hz)), int(round(T[1] * hz)) + 1) / hz; n = len(t); i0 = int(np.argmin(abs(t)))
    bump = lambda a, b, c, d: st(a, b, t) * (1 - st(c, d, t))
    # the clock of the run: the step on which he stands to kick lasts a little longer
    slow = 1 - (.40 if drive else .24) * bump(-.13, -.02, .10 if not drive else .16, .26 if not drive else .34); ph = np.zeros(n); ph[i0] = .055
    for i in range(i0, n - 1): ph[i + 1] = ph[i] + pace(S, v, ph[i]) * slow[i] / hz
    for i in range(i0, 0, -1): ph[i - 1] = ph[i] - pace(S, v, ph[i]) * slow[i] / hz
    u = v * (1 - (.16 if drive else .07) * bump(-.12, .06, .12, .42)); z = np.concatenate([[0], np.cumsum((u[1:] + u[:-1]) / 2) / hz]); z -= z[i0]
    wl = bump(-.27, -.12, .20 if drive else .15, .40 if drive else .31); wb = bump(-.33, -.11, .20, .48); wa = bump(-.38, -.16, .24, .56); turn = yawq(np.radians(delta))
    P = np.zeros((n, 3)); Q = np.zeros((n, 22, 4)); ti = lambda x: k['t'] + fps * (x * (1.0 if x < 0 else (1.15 if drive else 1.35))); hit = k['W'][k['t']]
    for i in range(n):
        h, q = pose(S, v, ph[i] % 1); W = world(q[None])[0]; a = ti(t[i]); K = sat(k['W'], a); L = sat(k['L'], a); g = (1.12 if drive else .62) if t[i] > 0 else 1.0; K = power(hit, K, g); R = lambda x: qmul(np.tile(turn, x.shape[:-1] + (1,)), x)
        W0 = slerp(W[0], R(K[0]), wb[i] * .62); l = q.copy()
        for b in (1, 2, 3, 4, 5): l[b] = slerp(q[b], L[b], wb[i] * (.8 if b < 4 else .7))
        for b in (6, 7, 8, 9, 10, 11, 12, 13): l[b] = slerp(q[b], L[b], wa[i] * .9)
        l[0] = W0; N_ = world(l[None])[0]; N_[14:18] = W[14:18]; leg = qmul(np.tile(axq([0, 0, 1], 17), (4, 1)), K[18:22]); N_[18:22] = slerp(W[18:22], R(leg), wl[i]); low = (.055 if drive else .04) * wb[i]
        P[i] = [h[0] + .05 * wb[i], h[1] - low, h[2] + z[i]]; Q[i] = N_
    Q = smooth_signs(Q); p = (ph - DOWN); con = [((p % 1) <= OFF_ - DOWN), (((p + .5) % 1) <= OFF_ - DOWN) & ~((t > -.2) & (t < .1))]
    for c in con:                                                              # no spell of a single picture
        for a, b in runs(c):
            if b - a < 3: c[a:b + 1] = False
    P, Q = plant(P, Q, con, blend=int(.075 * hz))
    # the foot meets the ball at the right height and never scrapes the grass
    X = fk(P, Q); w = bump(-.09, -.012, .012, .10); want = .062 if drive else .055
    for i in range(n):
        y = X[i, 21, 1]; d = (want - y) * w[i]; d = max(d, (.028 - y) * (0 if con[1][i] else 1)); d = max(d, .085 - (X[i, 20, 1] + d)) if not con[1][i] else d
        if abs(d) > .001: reach(P, Q, i, 18, 19, 20, X[i, 20] + [0, d, 0])
    X = fk(P, Q); s = slice(i0 % sub, None, sub); dr = np.array([np.sin(np.radians(delta)), np.cos(np.radians(delta))]); toe = X[i0, 21]; ball = toe[[0, 2]] + dr * .145
    j = i0 // sub; o = dict(name=f'{kind}_{style}_{v:.1f}_{delta:+d}', P=P[s], Q=smooth_signs(Q[s]), z=z[s], v=v, hit=j, dir=np.radians(delta), ball=[ball[0], ball[1] - z[i0]], con=[c[s] for c in con], ph=ph[s], ground=X[i0, 17]); return o
def cut(o, root=None):
    """seen from his point on the ground, which runs straight on"""
    n = len(o['P']); xz = np.stack([np.zeros(n), o['z']], 1); p = piece(o['P'], o['Q'], root=lambda y, x: (np.zeros(n), xz), con=o['con']); p.update(hit=o['hit'], ball=o['ball'], dir=o['dir'], v=o['v'], ph=o['ph']); return p
if __name__ == '__main__':
    rows = []
    for a in ((0, 3.0, 10, 'pass', '10_03'), (0, 4.6, 10, 'pass', '10_05'), (1, 6.2, 10, 'pass', '10_03'), (0, 3.4, 10, 'drive', '11_01'), (0, 5.2, 10, 'drive', '11_01'), (3, 6.8, 10, 'drive', '10_06')):
        o = kick(*a); p = cut(o); H = p['hit']; fr = [H + j for j in (-14, -11, -9, -7, -5, -4, -3, -2, -1, 0, 1, 2, 3, 5, 7, 9, 12, 15)]; z = o['z']; ball = [None] * p['n']
        for f in range(p['n']): ball[f] = (o['ball'][0], .11, o['ball'][1]) if f <= H else (o['ball'][0] + np.sin(o['dir']) * 18 * (f - H) / 30, .11, o['ball'][1] + np.cos(o['dir']) * 18 * (f - H) / 30)
        row = film(p, fr, z0=.6, gap=.98, ball=ball); rows.append(row); X = fk(o['P'], o['Q']); print(o['name'], 'ball', np.round(o['ball'], 2), 'standing toe', (X[H, 17] - [0, 0, z[H]]).round(2), 'toe', (X[H, 21] - [0, 0, z[H]]).round(2), 'hips', X[H, 0, 1].round(2), 'foot speed', (np.linalg.norm(np.gradient(X[:, 20], axis=0), axis=1) * 30)[H - 1:H + 2].max().round(1))
    show(rows, '/tmp/gd/c8.png', wide=18.2)

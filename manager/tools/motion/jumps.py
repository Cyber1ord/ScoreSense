# headers: recorded jumps, and the back and the neck that throw the head at the ball
from kicks import *
def whip(L, hit, much=1.):
    """the back bends away from the ball and snaps through it"""
    n = len(L); t = (np.arange(n) - hit) / 30; back = np.exp(-((t + .17) / .11) ** 2); through = np.exp(-((t - .05) / .10) ** 2); L = L.copy()
    for b, k in ((1, 5.), (2, 6.), (3, 5.), (4, 5.), (5, 9.)): L[:, b] = qmul(L[:, b], axq([1, 0, 0], much * (-k * 1.25 * back + k * 1.5 * through)))
    return smooth_signs(norm(L))
def header(n, before, after, lead=1, much=1.):
    P, Q = get(n); Q = P * 0 + 0 if False else Q; t = int(P[:, 1].argmax()); from_, to = max(0, t - before), min(len(P), t + after); p = piece(P, Q, from_ / 30, to / 30); p['hit'] = t - from_ - lead; p['q'] = whip(p['q'], p['hit'], much); X = fk(p['hip'], world(p['q']))[p['hit']]; f = X[5] + qrot(world(p['q'][p['hit']][None])[:, 5], np.array([[0, .10, .10]]))[0]; v = np.hypot(p['root'][:, 0], p['root'][:, 1])[:max(3, before - 8)].mean()
    p['ball'] = [float(f[0]), float(f[2] + .10)]; p['up'] = float(f[1]); p['dir'] = 0.; p['v'] = float(v); return p
def nod(style=0, v=2.8):
    """a header without a jump, out of a run"""
    S = STY[style]; n = 34; hit = 17; t = (np.arange(n) - hit) / 30; ph = np.zeros(n); ph[hit] = .10
    for i in range(hit, n - 1): ph[i + 1] = ph[i] + pace(S, v, ph[i]) / 30
    for i in range(hit, 0, -1): ph[i - 1] = ph[i] - pace(S, v, ph[i]) / 30
    o = [pose(S, v, x % 1) for x in ph]; H = np.array([a[0] for a in o]); L = whip(smooth_signs(np.array([a[1] for a in o])), hit, 1.15); H[:, 1] += .035 * np.exp(-(t / .09) ** 2); con = [(((ph - DOWN) % 1) <= OFF_ - DOWN), (((ph + .5 - DOWN) % 1) <= OFF_ - DOWN)]; P = H.copy(); P[:, 2] += v * t; p = piece(P, world(L), root=lambda y, x: (np.zeros(n), np.stack([0 * t, v * t], 1)), con=con); X = fk(p['hip'], world(p['q']))[hit]; f = X[5] + qrot(world(p['q'][hit][None])[:, 5], np.array([[0, .10, .10]]))[0]
    p.update(hit=hit, ball=[float(f[0]), float(f[2] + .10)], up=float(f[1]), dir=0., v=v); return p
if __name__ == '__main__':
    L = [header('143_06', 21, 22), header('127_26', 19, 24), header('49_05', 19, 20), header('127_21', 20, 24), nod()]; rows = []
    for p in L:
        H = p['hit']; fr = [max(0, min(p['n'] - 1, H + k)) for k in (-17, -13, -10, -7, -5, -3, -1, 0, 1, 3, 5, 8, 12, 16)]; b = [(p['ball'][0], p['up'], p['ball'][1]) if k <= H else None for k in range(p['n'])]; b = [x if i == H else None for i, x in enumerate(b)]; x, z, yaw = walk_out(p); rows.append(film(p, fr, z0=.6, gap=1.15, ball=[(None if q is None else (q[0] + x[H], q[1], q[2] + z[H])) for q in b])); print('hit', H, 'of', p['n'], 'ball at', np.round(p['ball'], 2), 'height', round(p['up'], 2), 'speed', round(p['v'], 1))
    show(rows, '/tmp/gd/c9.png', wide=16.5, high=2.7)

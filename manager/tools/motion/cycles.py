# one perfect double step from every good recording of a straight run
from base import *
N = 40  # pictures of a double step
def samp(q, t):
    i = np.floor(t).astype(int); u = (t - i); i = np.clip(i, 0, len(q) - 1); j = np.clip(i + 1, 0, len(q) - 1); u = u.reshape((-1,) + (1,) * (q.ndim - 1))
    return slerp(q[i], q[j], u) if q.shape[-1] == 4 else q[i] * (1 - u) + q[j] * u
def mir(h, q): return h * [-1, 1, 1], q[:, SW] * [1, 1, -1, -1]
def level(q, pitch=-4, k=.85):
    """the face looks ahead: whatever the recording says, the head is nearly level and straight"""
    W = world(q); n = len(q); f = qrot(W[:, 5], np.tile([0, 0, 1.], (n, 1))); u = qrot(W[:, 5], np.tile([0, 1., 0], (n, 1)))
    want = np.tile(axq([1, 0, 0], -pitch), (n, 1)); W5 = slerp(W[:, 5], want, k); 
    # the neck takes a third of the way
    W4 = slerp(W[:, 4], qmul(qmul(W5, qinv(W[:, 5])), W[:, 4]), .4); q = q.copy(); q[:, 4] = qmul(qinv(W[:, 3]), W4); q[:, 5] = qmul(qinv(W4), W5); return smooth_signs(q)
def cycle(name, lo=8, hi=16, verbose=True):
    P, Q = get(name); p = piece(P, Q, win=31); q, h, r = p['q'], p['hip'], p['root']; n = p['n']; best = None
    w = np.ones(22); w[[14, 15, 18, 19]] = 2.5; w[[4, 5, 9, 13, 17, 21]] = .2
    for T in np.arange(lo, hi, .25):
        for i in np.arange(0, n - 1 - T, .5):
            a = samp(q, np.array([i, i + 1.])); b = samp(q, np.array([i + T, min(i + T + 1, n - 1)])); hb, qb = mir(np.zeros((2, 3)), b); d = (w[:, None] * (1 - np.abs(np.sum(a * qb, -1)).T)).sum()
            c = d + .0006 * abs(T - 10)
            if best is None or c < best[0]: best = (c, i, T)
    c, i, T = best; m = N // 2; u = np.arange(m + 1) / m; t = i + u * T; qa, ha = samp(q, t), samp(h, t); 
    # the end becomes the mirror of the beginning: the rest is spread over the step, half at each end
    he, qe = mir(ha[-1:], qa[-1:]); s = u * u * (3 - 2 * u); mid_q = slerp(qa[0], qe[0], .5); mid_h = (ha[0] + he[0]) / 2; em_h, em_q = mir(mid_h[None], mid_q[None])
    out_q, out_h = [], []
    for k in range(m):
        d0 = qmul(mid_q, qinv(qa[0])); d1 = qmul(em_q[0], qinv(qa[-1])); d = slerp(d0, d1, s[k]); out_q.append(qmul(d, qa[k])); out_h.append(ha[k] + (mid_h - ha[0]) * (1 - s[k]) + (em_h[0] - ha[-1]) * s[k])
    q1, h1 = np.array(out_q), np.array(out_h); h2, q2 = mir(h1, q1); q = norm(np.concatenate([q1, q2])); h = np.concatenate([h1, h2]); j = np.arange(len(q)); v = r[int(i):int(i + T) + 1, 1].mean()
    # begin when the left foot is under the hips and carries him
    X = fk(h, world(q)); z = X[:, 16, 2] - X[:, 0, 2]; y = X[:, 16, 1]; lowest = [k for k in range(N) if z[k] >= 0 > z[(k + 1) % N] and y[k] < y.mean()]
    k = lowest[0] if lowest else int(np.argmin(y + .3 * np.abs(z))); q, h = np.roll(q, -k, 0), np.roll(h, -k, 0); q = level(smooth_signs(np.concatenate([q, q[:1]]))[:-1])
    X = fk(h, world(q)); h = h.copy(); h[:, 1] -= min(X[:, 17, 1].min(), X[:, 21, 1].min()) - .004
    if verbose: print(f'{name} v {v:.2f} step {T/30:.3f} s ({30/T:.2f}/s, {v*T/30:.2f} m) misfit {c:.4f} hip {h[:,1].min():.2f}-{h[:,1].max():.2f}')
    return dict(n=name, v=float(v), T=float(2 * T / 30), q=q, h=h, miss=float(c))
if __name__ == '__main__':
    L = []
    for n in '143_01 141_01 78_12 102_10 78_06 102_05 78_08 102_07 127_08 127_07 127_06 104_48 104_37 104_04 16_45 16_46 16_48 16_49 16_55 16_35 16_36 128_02 128_03 09_01 09_02 09_03 09_04 09_05 09_06 09_07 09_08 09_09 09_11 35_17 35_19 35_20 35_21 35_22 35_23 35_24 35_25 35_26 104_01 127_33 127_34 139_10'.split():
        try: L.append(cycle(n))
        except Exception as e: print(n, 'ERR', repr(e)[:100])
    np.save('cycles.npy', np.array(L, object), allow_pickle=True)
    rows = []
    for c in [x for x in L if x['miss'] < .25][:0]: pass

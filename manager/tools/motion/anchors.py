# the runners: for every style a row of double steps from a jog to a sprint, all with the same footfall
from base import *
from angles import side
D = {c['n']: c for c in np.load(HERE + '/cycles.npy', allow_pickle=True)}
N = 40; DOWN, OFF_ = -.06, .165       # the left foot comes down and leaves at these phases, in every cycle
def at(q, t):
    """cyclic sampling"""
    n = len(q); t = np.asarray(t, float) % n; i = np.floor(t).astype(int) % n; u = t - np.floor(t); j = (i + 1) % n; u = u.reshape((-1,) + (1,) * (q.ndim - 1))
    return slerp(q[i], q[j], u) if q.shape[-1] == 4 else q[i] * (1 - u) + q[j] * u
def tilt(W, b, deg): W[:, b] = qmul(axq([1, 0, 0], deg), W[:, b])      # forward is a positive angle
def events(h, q, v, T):
    m = 400; t = np.arange(m) / m * len(q); H, Q = at(h, t), at(q, t); X = fk(H, world(Q)); toe, ank = X[:, 17], X[:, 16]; vz = (np.roll(toe[:, 2], -3) - np.roll(toe[:, 2], 3)) / (6 * T / m); low = np.minimum(toe[:, 1], ank[:, 1] - .075); on = (low < low.min() + .028) & (vz < -.6 * v)
    k = np.where(on)[0]; k = np.where(k > m * .6, k - m, k) / m; k = k[(k > -.2) & (k < .3)]; a, b = k.min() - .004, k.max() + .004; s = -np.trapezoid(vz[on], dx=1 / m) * T; return a, b, abs(s)
def even(h, q, v, T):
    """turn the clock of a cycle so that the feet come down and leave at the common phases"""
    a, b, s = events(h, q, v, T); L = b - a; C = OFF_ - DOWN
    ph = np.arange(N) / N; half = (ph - DOWN) % .5; base = np.floor((ph - DOWN) / .5)
    u = np.where(half < C, half / C * L, L + (half - C) / (.5 - C) * (.5 - L)); src = a + base * .5 + u
    # a soft change of pace instead of a corner
    d = src - ph; f = np.fft.rfft(d); f[8:] = 0; d = np.fft.irfft(f, N); src = ph + d
    return at(h, src * len(q)), smooth_signs(at(q, src * len(q))), s
def sym(h, q):
    """left and right alike"""
    h2, q2 = mirror(np.roll(h, -N // 2, 0), np.roll(q, -N // 2, 0)); return (h + h2) / 2, slerp(q, q2, .5)
def lean(h, q, to, arms=1.):
    """the back as straight as wanted while the legs keep their way"""
    W = world(q); X = fk(h, W); tr = X[:, 4] - X[:, 0]; now = np.degrees(np.arctan2(tr[:, 2], tr[:, 1])).mean(); d = to - now; keep = W[:, 14:].copy()
    tilt(W, 0, d * .55)
    for b in range(1, 14): tilt(W, b, d if b not in (4, 5) else 0)
    W[:, 14:] = keep; return h, smooth_signs(local(W)), now
def ground(h, q, v, T, s=None):
    """the standing foot on the grass, moving back exactly as fast as he runs"""
    W = world(q); ph = np.arange(N) / N; on = {}
    for k, sd in enumerate('LR'): p = (ph + (.5 if k else 0) - DOWN) % 1; on[sd] = p <= (OFF_ - DOWN) + 1e-6
    h = h.copy(); X = fk(h, W); err = np.full(N, np.nan)
    for sd, t in (('L', 17), ('R', 21)): err[on[sd]] = X[on[sd], t, 1] - .012
    i = ~np.isnan(err); A = np.stack([np.ones(N), np.cos(4 * np.pi * ph), np.sin(4 * np.pi * ph)], 1); c = np.linalg.lstsq(A[i], err[i], rcond=None)[0]; h[:, 1] -= A @ c
    # the hips stay high and rise and fall by a few centimetres, never like a lunge
    y = h[:, 1]; f = np.fft.rfft(y); m = f[0].real / N; f2 = np.zeros_like(f); f2[2] = f[2]; w = np.fft.irfft(f2, N); a = np.abs(w).max() + 1e-9; h[:, 1] = max(m, .846) + w * min(1, .024 / a)
    X = fk(h, W)
    for sd in 'LR':
        a, b, c_, t = LEG[sd]
        for f in range(N):
            y = X[f, t, 1]; hl = X[f, c_, 1]
            if on[sd][f]: dy = .012 - y
            else: dy = max(0, .02 - y)
            dy = max(dy, .078 - hl) if on[sd][f] else max(dy, .085 - hl)
            if abs(dy) > .001: reach(h, W, f, a, b, c_, X[f, c_] + [0, dy, 0])
    return h, smooth_signs(local(W))
def faster(h, q, flex, back, knee, arm, turn=1.):
    """bigger strides: knees higher, heels closer, arms wider"""
    W = world(q); o = side(h, q)
    for sd in 'LR':
        a, b, c, t = LEG[sd]; f = o[sd]['thigh']; k = o[sd]['knee']; m = 12.; x = (np.arange(N) / N + (.5 if sd == 'R' else 0)) % 1; w = st(.15, .30, x) * (1 - st(.78, .93, x)); w = .12 + .88 * w; f0, k9 = f, k; f2 = np.where(f > m, m + (f - m) * flex, m + (f - m) * back); k0 = 25.; k2 = np.where(k > k0, k0 + (k - k0) * knee, k); f2 = f0 + (f2 - f0) * w; k2 = k9 + (k2 - k9) * w; tilt(W, a, -(f2 - f)); d = -((f2 - k2) - (f - k)); tilt(W, b, d); tilt(W, c, d); tilt(W, t, d)
    q = local(W)
    for up, fo in ((7, 8), (11, 12)):
        mean = norm(q[:, up].mean(0)); d = qmul(qinv(mean)[None], q[:, up]); d = np.where(d[:, :1] < 0, -d, d); ang = 2 * np.arccos(np.clip(d[:, :1], -1, 1)); ax = d[:, 1:] / np.maximum(np.sin(ang / 2), 1e-6); ang = ang * arm; q[:, up] = qmul(mean[None], np.concatenate([np.cos(ang / 2), np.sin(ang / 2) * ax], 1))
    for b in (1, 2, 3):
        mean = norm(q[:, b].mean(0)); q[:, b] = norm(mean + (q[:, b] - mean) * turn)
    return h, smooth_signs(norm(q))
def anchor(n, v=None, T=None, up=9, k=None, name=None):
    c = D[n]; h, q = c['h'], c['q']; V, T0 = c['v'], c['T']; h, q, s = even(h, q, V, T0); h, q = sym(h, q)
    if k: h, q = faster(h, q, *k)
    h, q, was = lean(h, q, up); h, q = ground(h, q, V, T0); h = h.copy(); h[:, 2] -= h[:, 2].mean(); h[:, 0] -= h[:, 0].mean(); return dict(n=name or n, v=v or V, T=T or T0, h=h, q=q, s=s, was=was)
if __name__ == '__main__':
    rows = []
    for n, v, T, up, k in (('16_35', None, None, 6, None), ('16_45', None, None, 8, None), ('78_12', None, None, 9, None), ('78_12', 6.5, .555, 9, (1.18, .92, 1.0, 1.15)), ('78_12', 8.6, .47, 9, (1.42, .88, 1.04, 1.3))):
        c = anchor(n, v, T, up, k); o = side(c['h'], c['q']); L = o['L']; print(f"{n} v {c['v']:.2f} T {c['T']:.2f} sweep {c['s']:.2f} lean was {c['was']:.0f}  thigh {L['thigh'].min():.0f}..{L['thigh'].max():.0f} knee {L['knee'].min():.0f}..{L['knee'].max():.0f} hip {c['h'][:,1].min():.3f}..{c['h'][:,1].max():.3f}")
        f = np.linspace(0, N, 13)[:-1].astype(int); rows.append([(0, .7 + i * 1.15, 0, c['h'][j], c['q'][j], None) for i, j in enumerate(f)])
    show(rows, '/tmp/gd/c3.png', wide=14.5)

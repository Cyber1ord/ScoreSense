# the runners: rows of double steps from a jog to a sprint for five men, and a run at any speed made from them
from anchors import *
FAST = (1.18, .92, 1.0, 1.15), (1.42, .88, 1.04, 1.30)
def feet_of(c, other):
    """the feet of another runner while a leg swings (where a recording turned the shoes oddly)"""
    for b in (16, 17, 20, 21): c['q'][:, b] = slerp(c['q'][:, b], other['q'][:, b], .8)
    c['h'], c['q'] = ground(c['h'], c['q'], c['v'], c['T']); return c
def mixc(a, b, u, **k):
    q = slerp(a['q'], b['q'], u); h = a['h'] * (1 - u) + b['h'] * u; v = a['v'] * (1 - u) + b['v'] * u; h, q = ground(h, q, v, 1); return dict(a, h=h, q=q, v=v, T=a['T'] * (1 - u) + b['T'] * u, s=a['s'] * (1 - u) + b['s'] * u, **k)
def styles():
    A = lambda n, v=None, T=None, up=8, k=None, s=None: (lambda c: dict(c, s=s or c['s']))(anchor(n, v, T, up, k)); f, g = FAST; p = A('78_12', up=9)
    S = [[A('16_36', up=6), A('16_45', up=8), p, A('78_12', 6.5, .555, 9, f, .76), A('78_12', 8.7, .468, 10, g, .85)],
         [A('35_17', up=6), A('35_22', up=7), A('78_06', up=9), A('78_06', 6.4, .560, 10, f, .78), A('78_06', 8.5, .474, 11, g, .86)],
         [A('16_35', up=7), A('143_01', up=8), A('127_06', up=11), A('127_06', 6.3, .550, 12, (1.25, 1.0, 1.10, 1.2), .78), A('127_06', 8.6, .460, 12, (1.55, .96, 1.18, 1.35), .86)],
         [feet_of(A('104_04', up=5), p), feet_of(A('104_48', T=.70, up=7), p), feet_of(A('104_48', 6.4, .580, 8, (1.30, 1.15, 1.22, 1.0), .78), p), feet_of(A('104_48', 8.6, .484, 9, (1.55, 1.15, 1.34, 1.08), .86), p)],
         [A('09_04', up=6), A('128_02', up=8), mixc(p, A('09_04', 4.6, .64, 9), .4), mixc(A('78_12', 6.5, .55, 9, f, .76), A('128_02', 6.5, .55, 9, (1.35, 1.2, 1.2, 1.2), .76), .4), mixc(A('78_12', 8.7, .462, 10, g, .85), A('128_02', 8.7, .462, 10, (1.6, 1.2, 1.28, 1.35), .85), .4)]]
    return S
def pose(S, v, ph):
    """one picture of a run: speed and phase"""
    V = [c['v'] for c in S]; i = int(np.clip(np.searchsorted(V, v) - 1, 0, len(S) - 2)); u = np.clip((v - V[i]) / (V[i + 1] - V[i]), 0, 1); a, b = S[i], S[i + 1]; t = np.array([ph * N])
    return at(a['h'], t)[0] * (1 - u) + at(b['h'], t)[0] * u, slerp(at(a['q'], t), at(b['q'], t), u)[0]
def clock(S, v):
    """seconds of a double step and how long a foot stands, at any speed"""
    V = np.array([c['v'] for c in S]); T = np.interp(v, V, [c['T'] for c in S]); s = np.interp(v, V, [c['s'] for c in S])
    if v < V[0]: T = S[0]['T'] * (1 + .25 * (V[0] - v)); s = S[0]['s'] * (v / V[0]) ** .5
    return T, min(s / v, T / 2 - .05)
def pace(S, v, ph):
    """phase per second"""
    T, tc = clock(S, v); C = OFF_ - DOWN; x = (ph - DOWN) % .5; r = C / tc, (.5 - C) / (T / 2 - tc); w = .03
    k = st(0, w, x) * (1 - st(C - w / 2, C + w / 2, x)) if x < .4 else st(.5 - w, .5, x) * .0; return r[1] + (r[0] - r[1]) * k
if __name__ == '__main__':
    S = styles(); np.save('styles.npy', np.array(S, object), allow_pickle=True); rows = []
    for i, s in enumerate(S):
        for c in s:
            print(i, c['n'], round(c['v'], 2), 'T', round(c['T'], 3), 'stands', round(c['s'] / c['v'], 3), 'hip', c['h'][:, 1].min().round(3), c['h'][:, 1].max().round(3))
        for c in s[-2:]:
            f = np.linspace(0, N, 13)[:-1].astype(int); rows.append([(0, .7 + j * 1.15, 0, c['h'][k], c['q'][k], None) for j, k in enumerate(f)])
    show(rows, '/tmp/gd/c6.png', wide=14.5, size=(1700, None))

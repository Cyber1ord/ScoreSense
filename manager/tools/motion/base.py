# tools for building movements: recordings, turns, joints, feet that stay where they stand, and pictures to look at
import os, sys, json, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from skel import *
from scipy.signal import savgol_filter, butter, filtfilt
HERE = os.path.dirname(os.path.abspath(__file__))
BP = np.load(HERE + '/bind.npz')['pos'].astype(float); IX = {b: i for i, b in enumerate(BONES)}; FPS = 30
OFF = np.array([BP[b] - BP[PAR[b]] if b else BP[0] * 0 for b in range(22)])
_src = {}
def takes():
    if not _src:
        _src['c'] = np.load(HERE + '/cmu2.npz'); _src['r'] = np.load(HERE + '/rb.npz')
    return _src
def get(n):
    s = takes(); z = s['c'] if n + '|p' in s['c'].files else s['r']; return z[n + '|p'].astype(float).copy(), z[n + '|q'].astype(float).copy()
def axq(ax, deg):
    a = np.radians(np.asarray(deg, float)) / 2; ax = np.asarray(ax, float); ax = ax / np.linalg.norm(ax); return np.concatenate([np.cos(a)[..., None], np.sin(a)[..., None] * ax], -1)
def yawq(a): a = np.asarray(a, float); z = np.zeros_like(a); return np.stack([np.cos(a / 2), z, np.sin(a / 2), z], -1)
def norm(q): return q / np.linalg.norm(q, axis=-1, keepdims=True)
def slerp(a, b, u):
    d = np.sum(a * b, -1, keepdims=True); b = np.where(d < 0, -b, b); return norm(a * (1 - u) + b * u)
def local(Q):
    L = Q.copy()
    for b in range(1, 22): L[:, b] = qmul(qinv(Q[:, PAR[b]]), Q[:, b])
    return L
def world(L):
    Q = L.copy()
    for b in range(1, 22): Q[:, b] = qmul(Q[:, PAR[b]], L[:, b])
    return Q
def fk(P, Q):
    X = np.zeros((len(P), 22, 3)); X[:, 0] = P
    for b in range(1, 22): X[:, b] = X[:, PAR[b]] + qrot(Q[:, PAR[b]], np.tile(OFF[b], (len(P), 1)))
    return X
def smooth(x, w):
    w = min(w, len(x) - (1 - len(x) % 2)); w = w if w % 2 else w - 1; return savgol_filter(x, w, 3, axis=0, mode='interp') if w >= 5 else x
def lowpass(x, hz, fps=30):
    b, a = butter(2, hz / (fps / 2)); return filtfilt(b, a, x, axis=0, padlen=min(len(x) - 1, 12))
def heading(P, Q, win=31):
    f = qrot(Q[:, 0], np.tile([0, 0, 1.], (len(P), 1))) + qrot(Q[:, 3], np.tile([0, 0, 1.], (len(P), 1))); return smooth(np.unwrap(np.arctan2(f[:, 0], f[:, 2])), win)
def st(a, b, x): u = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return u * u * (3 - 2 * u)
def smooth_signs(q):
    q = q.copy()
    for f in range(1, len(q)): s = np.sum(q[f] * q[f - 1], -1) < 0; q[f][s] *= -1
    return q
SW = [0, 1, 2, 3, 4, 5, 10, 11, 12, 13, 6, 7, 8, 9, 18, 19, 20, 21, 14, 15, 16, 17]
def mirror(P, Q):
    P = P * [-1, 1, 1]; Q = Q[:, SW] * [1, 1, -1, -1]; return P, Q
# ---- a leg or an arm that has to reach a place: hip, knee, ankle. Q = turns in the world, changed in place
def reach(P, Q, t, a, b, c, target, tip=True, keep=True, pole=None):
    """two bones a, b move joint c of picture t to `target`; the end keeps its turn in the world"""
    X = fk(P[t:t+1], Q[t:t+1])[0]; h, k, e = X[a], X[b], X[c]; l1, l2 = np.linalg.norm(k - h), np.linalg.norm(e - k); d = target - h; D = np.linalg.norm(d); m = (l1 + l2) * .9985
    if D > m: target = h + d * (m / D); D = m; d = target - h
    D = max(D, abs(l1 - l2) + 1e-3)
    u = (k - h) / l1; v = (e - k) / l2; ax = np.cross(u, v)
    if pole is not None: ax = np.asarray(pole, float)
    ln = np.linalg.norm(ax); ax = np.array([1., 0, 0]) if ln < 1e-5 else ax / ln
    ang = lambda x, y, z: np.arccos(np.clip((x*x + y*y - z*z) / (2*x*y), -1, 1)); d0 = np.linalg.norm(e - h)
    k0, k1, h0, h1 = ang(l1, l2, d0), ang(l1, l2, D), ang(l1, d0, l2), ang(l1, D, l2)
    q1 = qmul(axq(ax, np.degrees(h0 - h1)), Q[t, a]); q2 = qmul(axq(ax, np.degrees((h0 - h1) + (k0 - k1))), Q[t, b])
    e2 = h + qrot(q1[None], OFF[b][None])[0] + qrot(q2[None], OFF[c][None])[0]; s = between(e2 - h, target - h)
    Q[t, a] = norm(qmul(s, q1)); Q[t, b] = norm(qmul(s, q2))
LEG = {'L': (14, 15, 16, 17), 'R': (18, 19, 20, 21)}; ARM = {'L': (7, 8, 9), 'R': (11, 12, 13)}
def contacts(X, dy=0, v=.9, h=.065):
    con = []
    for t in (17, 21):
        sp = np.linalg.norm(np.gradient(X[:, t], axis=0), axis=1) * FPS; con.append((sp < v) & (X[:, t, 1] + dy < h))
    return con
def runs(mask):
    out = []; i = 0
    while i < len(mask):
        if mask[i]:
            j = i
            while j + 1 < len(mask) and mask[j + 1]: j += 1
            out.append((i, j)); i = j + 1
        else: i += 1
    return out
def plant(P, Q, con, blend=5):
    """feet that stand do not slide: every spell on the ground gets one place, before and after it the difference fades"""
    X = fk(P, Q); n = len(P); D = {}
    for s, k in (('L', 0), ('R', 1)):
        t = LEG[s][3]; d = np.zeros((n, 3)); w = np.zeros(n); f = LEG[s][2]
        for i, j in runs(con[k]):
            c = X[i:j+1, t].mean(0); c[1] = min(max(X[i:j+1, t, 1].min(), .0), .03)
            for q in range(max(0, i - blend), min(n, j + 1 + blend)):
                u = 1.0 if i <= q <= j else 1 - (i - q if q < i else q - j) / (blend + 1); u = u * u * (3 - 2 * u); e = X[min(max(q, i), j), t]; dd = (c - e) * u
                if u > w[q]: w[q] = u; d[q] = dd
        D[s] = d
    for s in 'LR':
        a, b, c, t = LEG[s]
        for q in range(n):
            if np.abs(D[s][q]).max() > 1e-4: reach(P, Q, q, a, b, c, X[q, c] + D[s][q])
    # nothing goes into the ground
    X = fk(P, Q)
    for s in 'LR':
        a, b, c, t = LEG[s]; low = np.maximum(0, .0 - X[:, t, 1]); low = np.maximum(low, .070 - X[:, c, 1])
        for q in np.where(low > .002)[0]: reach(P, Q, q, a, b, c, X[q, c] + [0, low[q], 0])
    return P, smooth_signs(Q)
def piece(P, Q, a=0, z=None, win=31, dy=0, root=None, con=None):
    """seen from the man's own point on the ground: hips, turns from joint to joint, speed of the point, feet on the ground"""
    n = len(P); i0 = int(round(a * FPS)); i1 = n if z is None else min(n, int(round(z * FPS))); yaw = heading(P, Q, win); xz = P[:, [0, 2]]
    if root is not None: yaw, xz = root(yaw, xz)
    else: xz = smooth(xz, win)
    c0 = con if con is not None else contacts(fk(P, Q), dy)
    P, Q, yaw, xz, c0 = P[i0:i1], Q[i0:i1], yaw[i0:i1], xz[i0:i1], [k[i0:i1] for k in c0]; g = lambda x: np.gradient(x, axis=0) * FPS; v = g(xz); w = g(yaw); c, s = np.cos(yaw), np.sin(yaw)
    vl = np.stack([v[:, 0]*c - v[:, 1]*s, v[:, 0]*s + v[:, 1]*c], 1); d = np.stack([P[:, 0] - xz[:, 0], P[:, 2] - xz[:, 1]], 1); dl = np.stack([d[:, 0]*c - d[:, 1]*s, d[:, 0]*s + d[:, 1]*c], 1)
    L = local(Q); L[:, 0] = qmul(yawq(-yaw), Q[:, 0]); L = np.where(L[..., :1] < 0, -L, L); L[:, 0] = smooth_signs(L[:, :1])[:, 0]
    return dict(hip=np.stack([dl[:, 0], P[:, 1] + dy, dl[:, 1]], 1), q=L, root=np.stack([vl[:, 0], vl[:, 1], w], 1), con=c0[0] * 1 + c0[1] * 2, n=len(P))
def walk_out(p):
    """the place of the root for every picture of a piece"""
    yaw = np.concatenate([[0], np.cumsum(p['root'][:-1, 2]) / FPS]); c, s = np.cos(yaw), np.sin(yaw); v = p['root']; x = np.concatenate([[0], np.cumsum((v[:, 0]*c + v[:, 1]*s)[:-1]) / FPS]); z = np.concatenate([[0], np.cumsum((-v[:, 0]*s + v[:, 1]*c)[:-1]) / FPS]); return x, z, yaw
# ---- pictures
def show(rows, out, wide=14, size=(2200, None), high=2.35, **o):
    """rows = lists of (x, z, yaw, hip, local turns, ball or None)"""
    d = [len(rows), wide, high]
    for r, row in enumerate(rows):
        for x, z, yaw, h, q, b in row: d += [r, x, 0, z, yaw] + (list(b) if b is not None else [0, -9, 0]) + list(h) + list(np.asarray(q).reshape(-1))
    np.array(d, '<f4').tofile('/tmp/gd/chrono.bin'); h = int(size[0] * len(rows) * high / wide); subprocess.run(['/tmp/gd/chrono.sh', out, f'{size[0]}x{size[1] or h}'] + [f'{k}={v}' for k, v in o.items()], check=False)
def film(p, frames, z0=0, gap=None, ball=None):
    """a piece as a row of figures: gap = metres between them (None: where they really are)"""
    x, z, yaw = walk_out(p); row = []
    for i, f in enumerate(frames):
        X, Z = (x[f], z[f] + z0) if gap is None else (0, z0 + i * gap); y = yaw[f]; b = None
        if ball is not None and ball[f] is not None: bx, by, bz = ball[f]; b = (bx - x[f] + X, by, bz - z[f] + Z)
        row.append((X, Z, y, p['hip'][f], p['q'][f], b))
    return row

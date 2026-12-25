"""the pattern of shirt and shorts on the trained body, and the way from the figure as it was made to a standing man"""
import sys; sys.path.insert(0, '/tmp/cloth')
from body import *
import build_people as BP, trimesh, struct as st_
B = bind(); st = smoothstep; CZ = .014
FR = 50
def lips(K):
    u, k = K['u'], K['k']; bx = lambda a: (u[:, 0] >= a[0]) & (u[:, 0] <= a[1]) & (u[:, 1] >= a[2]) & (u[:, 1] <= a[3])
    return ((k == 2) & (bx((.655, .68, .6985, .92)) | bx((.322, .348, .6985, .92)))) | ((k == 3) & (bx((.292, .316, .7, .98)) | bx((.684, .708, .7, .98))))
def without(K, bad):
    I = K['i'][~bad[K['i']].all(1)]; used = np.unique(I); new = np.full(len(K['p']), -1); new[used] = np.arange(len(used)); return {**{x: K[x][used] for x in 'pubwkn'}, 'd': np.zeros((len(used), 0)), 'i': new[I]}
def weld(p, dec=5): q, first, w = np.unique(np.round(p, dec), axis=0, return_index=True, return_inverse=True); return q, first, w.ravel()
def ringof(I, w):
    e = np.sort(np.concatenate([w[I][:, [0, 1]], w[I][:, [1, 2]], w[I][:, [2, 0]]]), 1); e = e[e[:, 0] != e[:, 1]]; E, c = np.unique(e, axis=0, return_counts=True); return E[c == 1]
class Trunk:
    """how far the body reaches in every direction at every height (arms left out)"""
    def __init__(s, P, T, W):
        arm = W[:, [7, 8, 9, 11, 12, 13]].sum(1); keep = (arm[T].max(1) < .5) & (P[T][:, :, 1].mean(1) < 1.56); s.m = trimesh.Trimesh(P, T[keep], process=False); s.y = np.arange(.80, 1.50, .01); s.a = np.linspace(-np.pi, np.pi, 145)[:-1]
        ray = trimesh.ray.ray_pyembree.RayMeshIntersector(s.m); O = np.array([[0, y, CZ] for y in s.y for _ in s.a]); D = np.array([[np.cos(a), 0, np.sin(a)] for _ in s.y for a in s.a]); loc, idx, _ = ray.intersects_location(O, D, multiple_hits=True); r = np.zeros(len(O)); np.maximum.at(r, idx, np.hypot(loc[:, 0], loc[:, 2] - CZ)); s.r = r.reshape(len(s.y), len(s.a)); s.r[s.r < .05] = np.nan
        for row in s.r: bad = np.isnan(row); row[bad] = np.interp(s.a[bad], s.a[~bad], row[~bad], period=2 * np.pi) if (~bad).any() else .14
    def soft(s, da=.22, dy=.035):
        from scipy.ndimage import gaussian_filter1d
        # cloth goes straight over every hollow: the convex line around each cut
        out = []
        for row in s.r:
            x = np.c_[np.cos(s.a), np.sin(s.a)] * row[:, None]; from scipy.spatial import ConvexHull; h = x[ConvexHull(x).vertices]; h = np.r_[h, h[:1]]; d = np.c_[np.cos(s.a), np.sin(s.a)]; best = np.zeros(len(s.a))
            for p, q in zip(h[:-1], h[1:]):
                e = q - p; den = d[:, 0] * e[1] - d[:, 1] * e[0]; ok = abs(den) > 1e-12; t = np.where(ok, (p[0] * e[1] - p[1] * e[0]) / np.where(ok, den, 1), -1); u = np.where(ok, (p[0] * d[:, 1] - p[1] * d[:, 0]) / np.where(ok, den, 1), -1); best = np.where(ok & (t > 0) & (u >= -1e-6) & (u <= 1 + 1e-6), np.maximum(best, t), best)
            out.append(best)
        g = gaussian_filter1d(gaussian_filter1d(np.array(out), da / (s.a[1] - s.a[0]), axis=1, mode='wrap'), dy / .01, axis=0, mode='nearest'); return np.maximum(g, s.r)
    def at(s, g, a, y):
        fy = np.clip((y - s.y[0]) / .01, 0, len(s.y) - 1.001); fa = ((a + np.pi) / (2 * np.pi) * len(s.a)) % len(s.a); i, j = fy.astype(int), fa.astype(int) % len(s.a); u, v = fy - i, fa - np.floor(fa); j2 = (j + 1) % len(s.a); return (g[i, j] * (1 - v) + g[i, j2] * v) * (1 - u) + (g[i + 1, j] * (1 - v) + g[i + 1, j2] * v) * u

def sleeve(u):
    """by its place on the picture: 1 = sleeve, 0 = shirt. The same curve as in shaders/cloth.gdshaderinc"""
    q = np.c_[u[:, 0], 1 - u[:, 1]] * 640; k = (q[:, 1] - 286) / 70; k2 = np.minimum(k * k, 2.2); return np.minimum(q[:, 0], 640 - q[:, 0]) < 253 - 30 * k2

def single(K):
    """shirt and sleeves as one layer: what was cut out twice is there only once, and both hang together"""
    _, _, w = weld(K['p']); I, k = K['i'], K['k']; key = np.sort(w[I], 1); top = np.isin(k[I[:, 0]], (1, 2)); order = np.argsort(k[I[:, 0]] == 1, kind='stable'); seen, keep = set(), np.ones(len(I), bool)
    for f in order:
        if not top[f]: continue
        t = tuple(key[f]); keep[f] = t not in seen; seen.add(t)
    I = I[keep]; kk = np.where(np.isin(k, (1, 2)), 1, k); _, first, at = np.unique(np.c_[np.round(K['p'], 5), np.round(K['u'], 4), kk], axis=0, return_index=True, return_inverse=True); at = at.ravel()
    m = {x: K[x][first] for x in 'pubwn'}; m['k'] = kk[first]; m['i'] = at[I]; m['d'] = np.zeros((len(first), 0)); return m

def build(ease=((.80, .020), (.88, .019), (.97, .022), (1.08, .030), (1.18, .024), (1.28, .014), (1.36, .010)), hem=.862, levels=3):
    b = dict(np.load('/tmp/cloth/m021.npz')); P = trained(b['p'], b['w'], B); T = b['i']; W = b['w']
    K = BP.L('kit'); K = without(K, lips(K)); K = without(K, K['k'] == 4); K = single(K)
    K['p'] = trained(K['p'], full(K), B)
    k = K['k']; p = K['p']; trunk = Trunk(P, T, W); soft = trunk.soft(); trunk.hull = soft
    # the shirt is longer than the old one, which was tucked in: what was below the ribs is drawn out to the hem, every column by its own length
    q, first, w = weld(p); E = ringof(K['i'][k[K['i'][:, 0]] == 1], w); e = q[np.unique(E)]; e = e[e[:, 1] < 1.05]; ea = np.arctan2(e[:, 2] - CZ, e[:, 0]); o = np.argsort(ea); Y = 1.12
    s = (k == 1) & (p[:, 1] < Y) & (abs(p[:, 0]) < .22); a = np.arctan2(p[s, 2] - CZ, p[s, 0]); y0 = np.interp(a, ea[o], e[o, 1], period=2 * np.pi); t = np.clip((Y - p[s, 1]) / (Y - y0), 0, 1); on = np.isin(w[np.where(s)[0]], np.unique(E)); t = np.where(on, 1., np.where(t > .72, .72 + (t - .72) * .45, t)); p[s, 1] = Y - t * (Y - hem)
    # waistband on the hips, and from there down slowly into the old cut
    s = k == 3; a = np.arctan2(p[s, 2] - CZ, p[s, 0]); r = np.hypot(p[s, 0], p[s, 2] - CZ); y = p[s, 1]; f = st(.80, .90, y); goal = trunk.at(soft, a, y) + .005; rn = r + (np.minimum(goal, r) - r) * f; p[s, 0] = np.cos(a) * rn; p[s, 2] = CZ + np.sin(a) * rn
    K = flat_edges(K); p, k = K['p'], K['k']
    # sleeves end well above the elbow
    for s_, j, e in ((1, 7, 8), (-1, 11, 12)):
        ax = B[e] - B[j]; ax = ax / np.linalg.norm(ax); t = (p - B[j]) @ ax; g = (k == 1) & (p[:, 0] * s_ > .2) & (t > .06); p[g] -= ((t[g] - .06) * .13)[:, None] * ax
    n = np.zeros_like(p)
    for z in (1, 3): i = K['i'][k[K['i'][:, 0]] == z]; m = BP.smooth(p, i); n[k == z] = m[k == z]
    K['n'] = n; k0 = {x: v.copy() for x, v in K.items()}
    for _ in range(levels): K = BP.finer(K)
    p, k = K['p'], K['k']; a = np.arctan2(p[:, 2] - CZ, p[:, 0]); r = np.hypot(p[:, 0], p[:, 2] - CZ); y = p[:, 1]
    goal = trunk.at(soft, a, y) + curve(y, ease); f = (1 - st(1.24, 1.38, y)) * (k == 1) * ~sleeve(K['u']); _, _, w3 = weld(p); low = np.full(w3.max() + 1, 9.); np.minimum.at(low, w3, f); f = low[w3]; rn = r + (goal - r) * f; p[:, 0] = np.where(k == 1, np.cos(a) * rn, p[:, 0]); p[:, 2] = np.where(k == 1, CZ + np.sin(a) * rn, p[:, 2])
    straight(K)
    return b, P, T, W, k0, K, trunk

def loops(E):
    at = {}
    for x, y in E: at.setdefault(int(x), []).append(int(y)); at.setdefault(int(y), []).append(int(x))
    seen, out = set(), []
    for s in at:
        if s in seen: continue
        L, c = [s], s; seen.add(s)
        while True:
            nx = [x for x in at[c] if x not in seen]
            if not nx: break
            c = nx[0]; seen.add(c); L.append(c)
        out.append(L)
    return out

def flat_edges(K):
    """the raw kit has its edges rolled in: they are turned out straight, every end of a sleeve or a leg lies in one plane; and holes of one triangle are closed"""
    p, k = K['p'], K['k']; q, first, w = weld(p); more = []
    for z in (1, 3):
        i = K['i'][k[K['i'][:, 0]] == z]; E = ringof(i, w); ring = np.unique(E); wi = w[i]
        for L in loops(E):
            if len(L) == 3:                                                       # a hole
                f = [[v for v in np.where(w == x)[0] if k[v] == z] for x in L]; best = min(((np.ptp(K['u'][[a, b, c]], axis=0).sum(), (a, b, c)) for a in f[0] for b in f[1] for c in f[2]))[1]; a, b, c = best
                nb = i[(np.isin(wi, L).sum(1) == 2)][0]; n0 = np.cross(p[nb[1]] - p[nb[0]], p[nb[2]] - p[nb[0]]); n1 = np.cross(p[b] - p[a], p[c] - p[a]); more.append((a, b, c) if n0 @ n1 > 0 else (a, c, b)); print('   hole closed at', q[L].mean(0).round(2)); continue
            mid = q[L].mean(0)
            if z == 1 and abs(mid[0]) > .2: s = np.sign(mid[0]); j, e = (7, 8) if s > 0 else (11, 12)
            elif z == 3 and mid[1] < .7: s = np.sign(mid[0]); j, e = (14, 15) if s > 0 else (18, 19)
            else: continue
            ax = B[e] - B[j]; ax = ax / np.linalg.norm(ax) if z == 1 else np.array([0, -1., 0]); o = B[j] if z == 1 else np.array([mid[0], B[j][1], mid[2]]); T_ = (q - o) @ ax; near = o + T_[:, None] * ax; r = np.linalg.norm(q - near, axis=1); all_nb = np.unique(wi[np.isin(wi, L).any(1)]); all_nb = all_nb[~np.isin(all_nb, ring)]; end = max(T_[L].mean(), T_[all_nb].max() + .012)
            for x in L:
                nb = np.unique(wi[(wi == x).any(1)]); nb = nb[~np.isin(nb, ring)]
                if not len(nb): continue
                want = max(r[nb].mean(), r[x]) * (1.0 if z == 1 else 1.0); d = (q[x] - near[x]) / max(r[x], 1e-6); p[(w == x) & (k == z)] = o + ax * end + d * want
    if more: K['i'] = np.r_[K['i'], np.array(more)]
    return K

def straight(K, wide=.05):
    """every open edge runs in a calm curve; the cloth beside it goes along"""
    from scipy.spatial import cKDTree
    p, k = K['p'], K['k']
    for z in (1, 3):
        i = K['i'][k[K['i'][:, 0]] == z]; q, first, w = weld(p); E = ringof(i, w)
        for L in loops(E):
            if len(L) < 12: continue
            x = q[L]; l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[x, x[:1]], axis=0), axis=1))]; t = l[:-1] / l[-1] * 2 * np.pi; n = 4 if x[:, 1].mean() > 1.45 else 2
            F = np.stack([np.ones_like(t)] + [f(j * t) for j in range(1, n + 1) for f in (np.cos, np.sin)], 1); g = np.gradient(l[:-1]); c = np.linalg.lstsq(F * g[:, None] ** .5, x * g[:, None] ** .5, rcond=None)[0]; move = F @ c - x
            if n == 2 and x[:, 1].mean() < .9 and z == 1: move[:, 1] = x[:, 1].mean() + .006 * np.cos(t * 0) - .006 - x[:, 1]
            s = np.where(k == z)[0]; d, o = cKDTree(x).query(p[s], k=4); e = np.exp(-(d / .012) ** 2) + 1e-9; e /= e.sum(1, keepdims=True); f = 1 - st(0, wide, d[:, 0]); p[s] += (move[o] * e[:, :, None]).sum(1) * f[:, None]
            print('   edge of', len(L), 'at', x.mean(0).round(2), 'moved up to', round(float(np.linalg.norm(move, axis=1).max() * 1000), 1), 'mm')

def outside(p, k, P, T, W, gap=.0045, rounds=6):
    """nothing of the cloth may begin inside the body"""
    arm = W[:, [7, 8, 9, 11, 12, 13]].sum(1); ta = arm[T].mean(1); body = trimesh.Trimesh(P, T, process=False); vn = body.vertex_normals
    trunk_, arms = T[(ta < .6)], T[(ta > .25)]
    for _ in range(rounds):
        worst = 0
        for who, tri in ((np.isin(k, (1, 3)), trunk_), (k == 2, arms)):
            i = np.where(who)[0]; m = trimesh.Trimesh(P, tri, process=False); c, d, f = trimesh.proximity.closest_point(m, p[i]); bary = trimesh.triangles.points_to_barycentric(P[tri[f]], c); n = (vn[tri[f]] * bary[:, :, None]).sum(1); n /= np.linalg.norm(n, axis=1, keepdims=True); s = ((p[i] - c) * n).sum(1); bad = s < gap; p[i[bad]] += n[bad] * (gap - s[bad])[:, None]; worst = max(worst, float((gap - s).max()))
        if worst < .0003: break
    return p

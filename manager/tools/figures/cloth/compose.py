"""writes the kit, the bare skin and the necks for the game, and the relief of the folds. compose.py [heads: all | 0,3,..]"""
import sys, pickle; sys.path.insert(0, '/tmp/cloth')
from togame import *
import cv2
D = pickle.load(open('/tmp/cloth/parts.pkl', 'rb')); X, N, shade, J = D['X'], D['N'], D['shade'], D['J']; parts = D['parts']; F = 1.35; MORE = 2.1; S = 1024
def frame_(m):
    """normals so that they are right in the pose in which the cloth fell"""
    W = full({'p': m['p'], 'b': m['b'], 'w': m['w']}); A = np.einsum('ik,kab->iab', W, J[:, :3, :3]); n = BP.smooth(m['posed'], m['i']); m['n'] = norm(np.linalg.solve(A, n[..., None])[..., 0]); return A, n
def relief(m2, A2, n2):
    t = BP.across(m2); T = norm(np.einsum('iab,ib->ia', A2, t[:, :3])); B_ = np.cross(n2, T) * t[:, 3:]; i = m2['i']; e = np.sort(np.concatenate([i[:, [0, 1]], i[:, [1, 2]], i[:, [2, 0]]]), 1); E = np.unique(e, axis=0); a, b = E.T
    nl, tl, bl = (np.r_[v, (v[a] + v[b]) / 2] for v in (n2, T, B_)); assert len(nl) == len(N); c = np.linalg.solve(np.stack([tl, bl, nl], -1), N[..., None])[..., 0]; s = c[:, :2] / np.maximum(c[:, 2:], .25); pit = np.r_[m2['pit'], (m2['pit'][a] + m2['pit'][b]) / 2]; s = np.where((LV[3]['k'] == 1)[:, None], s * st(.30, .70, shade)[:, None] * (1 - pit)[:, None], s); s = np.clip(s * MORE, -F * .98, F * .98); print('folds: slope', np.percentile(np.abs(s), [50, 90, 99]).round(2)); return s
def paint(v, uv, tri, size, dense=16):
    """values at the points -> a picture, by many small samples in every triangle"""
    g = [(a, b) for a in range(dense) for b in range(dense - a)]; b1 = np.array([(a + 1 / 3) / dense for a, b in g]); b2 = np.array([(b + 1 / 3) / dense for a, b in g]); w = np.stack([1 - b1 - b2, b1, b2], 1); out = np.zeros((size, size, v.shape[1])); cnt = np.zeros((size, size))
    for w_ in w:
        p = (uv[tri] * w_[None, :, None]).sum(1); x = np.clip((p[:, 0] * size).astype(int), 0, size - 1); y = np.clip((p[:, 1] * size).astype(int), 0, size - 1); np.add.at(out, (y, x), (v[tri] * w_[None, :, None]).sum(1)); np.add.at(cnt, (y, x), 1)
    return out / np.maximum(cnt, 1)[..., None], cnt > 0
def socks():
    K = BP.loose(BP.L('kit')); K = without(K, K['k'] != 4); K['p'] = trained(K['p'], full(K), B, thigh=1.0); K['n'] = BP.smooth(K['p'], K['i']); return K
def join(ms):
    out = {}; at = np.cumsum([0] + [len(m['p']) for m in ms])
    for x in 'pubwkn': out[x] = np.concatenate([m[x] for m in ms])
    out['i'] = np.concatenate([m['i'] + o for m, o in zip(ms, at)]); out['d'] = np.zeros((at[-1], 0)); return out, at
if __name__ == '__main__':
    m2 = parts[2]; A2, n2 = frame_(m2); s = relief(m2, A2, n2)
    # what of the shorts lies under the shirt gets narrower, so that it never comes through
    h = (m2['k'] == 3); y = m2['p'][h, 1]; f = 1 - .13 * st(.868, .905, y); m2['p'][h, 0] *= f; m2['p'][h, 2] = CZ + (m2['p'][h, 2] - CZ) * f
    so0 = socks(); so1 = BP.round_edges(BP.finer(so0)); so1['n'] = BP.smooth(so1['p'], so1['i']); kit, at = join([m2, so1]); K = LV
    mid = np.concatenate([LV[1]['i'], so0['i'] + at[1]]); far = np.concatenate([LV[0]['i'], so0['i'] + at[1]])
    print('kit', len(kit['p']), 'points', len(kit['i']), '/', len(mid), '/', len(far), 'faces')
    # relief: new for shirt and shorts, socks as they were
    uv = np.c_[LV[3]['u'][:, 0], 1 - LV[3]['u'][:, 1]]; val = np.c_[s / F * .5 + .5, np.clip(shade, 0, 1)]; pic, there = paint(val, uv, LV[3]['i'], S); old = cv2.cvtColor(cv2.imread(BP.PIC + 'kit_n.png'), cv2.COLOR_BGR2RGB) / 255.
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    dd, (iy, ix) = distance_transform_edt(~there, return_indices=True); near = dd < 7; new = np.where(near[..., None], pic[iy, ix], np.dstack([old[..., :2], np.ones((S, S))])); 
    so_uv = np.c_[so1['u'][:, 0], 1 - so1['u'][:, 1]]; _, is_sock = paint(np.ones((len(so_uv), 1)), so_uv, so1['i'], S, 24); new = np.where((is_sock & ~there)[..., None], np.dstack([.5 + (old[..., :2] - .5) * .7, np.ones((S, S))]), new)
    cv2.imwrite('/tmp/cloth/kit_n.png', cv2.cvtColor((np.clip(new, 0, 1) * 255 + .5).astype(np.uint8), cv2.COLOR_RGB2BGR))
    # every point knows its place on the cloth in metres: how far to the side of the middle, how high; and how far it is to the collar and to the nearest hem
    *_, trunk = build(); n = len(m2['p']); p = P3[:n]; u = m2['u']; k = m2['k']; front = (1 - u[:, 1]) * 640 > 303; ease = ((.80, .020), (.88, .019), (.97, .022), (1.08, .030), (1.18, .024), (1.28, .014), (1.36, .010))
    g = trunk.hull + curve(trunk.y, ease)[:, None]; a = np.r_[trunk.a, trunk.a + 2 * np.pi]; g2 = np.c_[g, g]; px, pz = g2 * np.cos(a), g2 * np.sin(a); L = np.c_[np.zeros(len(g)), np.cumsum(np.hypot(np.diff(px, axis=1), np.diff(pz, axis=1)), 1)]
    def along(ang, y):
        fy = np.clip((y - trunk.y[0]) / .01, 0, len(trunk.y) - 1.001); i = fy.astype(int); v = fy - i; fa = (ang - a[0]) / (a[1] - a[0]); j = np.clip(fa.astype(int), 0, len(a) - 2); t = fa - j; at_ = lambda r: L[r, j] * (1 - t) + L[r, j + 1] * t; return at_(i) * (1 - v) + at_(i + 1) * v
    ang = np.arctan2(p[:, 2] - CZ, p[:, 0]); mid_ = np.where(front, np.pi / 2, 3 * np.pi / 2); an = np.where(front, np.where(ang < -np.pi / 2, ang + 2 * np.pi, ang), np.where(ang < np.pi / 2, ang + 2 * np.pi, ang)); arc = np.where(front, along(mid_, p[:, 1]) - along(an, p[:, 1]), along(an, p[:, 1]) - along(mid_, p[:, 1])); arc = np.where(p[:, 0] * arc < 0, -arc, arc)
    f = st(1.28, 1.42, p[:, 1]); side = arc * (1 - f) + p[:, 0] * 1.06 * f; place = np.c_[np.where(k == 1, side, 0), np.where(k == 1, p[:, 1], 0)]
    from scipy.spatial import cKDTree
    q_, first_, w_ = weld(p); dist = np.full((n, 2), 1.)
    for z in (1, 3):
        i_ = m2['i'][k[m2['i'][:, 0]] == z]; E = ringof(i_, w_)
        for Lp in loops(E):
            c_ = q_[Lp].mean(0); col = 0 if c_[1] > 1.45 else 1
            if z == 3 and c_[1] > .9: continue
            seg = np.concatenate([q_[E[np.isin(E, Lp).all(1)]] @ np.array([1.]) if False else (q_[E[:, 0]] * (1 - t) + q_[E[:, 1]] * t)[np.isin(E, Lp).all(1)] for t in np.linspace(0, 1, 9)]); s_ = np.where(k == z)[0]; d_, _ = cKDTree(seg).query(p[s_]); dist[s_, col] = np.minimum(dist[s_, col], d_)
    more_ = len(kit['p']) - n; kit['place'] = np.r_[place, np.zeros((more_, 2))]; kit['dist'] = np.r_[dist, np.ones((more_, 2))]; print('side', place[k == 1][:, 0].min().round(3), place[k == 1][:, 0].max().round(3))
    pickle.dump(dict(kit=kit, mid=mid, far=far), open('/tmp/cloth/kit_final.pkl', 'wb'))

"""from the fallen cloth to the parts of the game: shape bent back into the figure as it was made, fine folds as relief, shade between the folds"""
import sys, pickle; sys.path.insert(0, '/tmp/cloth')
from pattern import *
from scipy.spatial import cKDTree
import scipy.sparse as sp
FALL = sys.argv[1] if len(sys.argv) > 1 else 'out2.bin'
d = np.load('/tmp/cloth/setup.npz'); K0, K3 = pickle.load(open('/tmp/cloth/kits.pkl', 'rb')); J = d['J'][-1]
x = np.fromfile('/tmp/cloth/' + FALL, '<f4').reshape(-1, 3).astype(float); q, I, kk = d['q'], d['I'], d['kk']; q0, w0 = d['q0'], d['w']
norm = BP.norm
# every point of the finest pattern: where on the even net it lies, and so where it fell to
P3 = q0[w0]; k3 = K3['k']; n_sim = BP.smooth(x, I)
for _ in range(3): a_ = n_sim.copy(); [np.add.at(a_, I[:, j], n_sim[I[:, (j + 1) % 3]] * .5) or np.add.at(a_, I[:, j], n_sim[I[:, (j + 2) % 3]] * .5) for j in range(3)]; n_sim = norm(a_)                  # the threads of the net itself must not show
X = np.zeros_like(P3); N = np.zeros_like(P3); shade = np.ones(len(P3))
def openness(p, i, n, reach=.07, rays=96):
    m = dict(p=p, i=i, n=n); return BP.sky(m, [], reach)
u1, inv = np.unique(np.round(P3, 6), axis=0, return_inverse=True); inv = inv.ravel()
ao = openness(x, I, n_sim); print('shade in the folds', np.percentile(ao, [1, 10, 50, 90]).round(2))
for z in (1, 3):
    t = I[(kk[I] == 3).all(1)] if z == 3 else I[~(kk[I] == 3).any(1)]; s = np.where(k3 == z)[0]; m = trimesh.Trimesh(q, t, process=False); c, _, f = trimesh.proximity.closest_point(m, P3[s]); b = trimesh.triangles.points_to_barycentric(q[t[f]], c); b = np.clip(b, 0, 1); b /= b.sum(1, keepdims=True)
    X[s] = (x[t[f]] * b[:, :, None]).sum(1); N[s] = norm((n_sim[t[f]] * b[:, :, None]).sum(1)); shade[s] = (ao[t[f]] * b).sum(1)
# the levels: 0 = the raw kit, 3 = the finest. The first points of every level are the points of the one before
def count(level):
    K = {a: b_.copy() for a, b_ in K0.items()}; out = [K]
    for _ in range(level): K = BP.finer(K); out.append(K)
    return out
LV = count(3); assert len(LV[3]['p']) == len(P3), (len(LV[3]['p']), len(P3))
# who holds the cloth: above the ribs as before, further down like the shorts under it, and evenly all around
def weights(level):
    K = LV[level]; n = len(K['p']); W = full(K); p = P3[:n]; k = K['k']; _, _, w = weld(p); m = w.max() + 1
    sh = np.where(k == 3)[0]; s = np.where((k == 1) & (p[:, 1] < 1.14) & (abs(p[:, 0]) < .24))[0]; dd, o = cKDTree(p[sh]).query(p[s] * [1, 1, 1], k=6); e = np.exp(-(dd / (.02 + dd[:, :1])) ** 2); e /= e.sum(1, keepdims=True); hip = (W[sh][o] * e[:, :, None]).sum(1); f = (1 - st(.93, 1.10, p[s, 1]))[:, None]; W[s] = W[s] * (1 - f) + hip * f
    one = np.zeros((m, 22)); np.add.at(one, w, W); one /= one.sum(1, keepdims=True); i = w[K['i']]; e = np.concatenate([i[:, [0, 1]], i[:, [1, 2]], i[:, [2, 0]]]); e = e[e[:, 0] != e[:, 1]]; A = sp.coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(m, m)).tocsr(); A.data[:] = 1; A = sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    y = np.zeros(m); y[w] = p[:, 1]; sx = np.zeros(m); sx[w] = abs(p[:, 0]); is1 = np.zeros(m, bool); is1[w[k == 1]] = True; soft = np.where(is1, .7 * (1 - st(1.02, 1.18, y)) + .12, .10)[:, None]
    for _ in range(90 if level > 1 else 24): one = one * (1 - soft) + (A @ one) * soft
    W = one[w]; s1 = np.where((k == 1) & (p[:, 1] < 1.05) & (abs(p[:, 0]) < .24))[0]; s3 = np.where((k == 3) & (p[:, 1] > .74))[0]; dd, o = cKDTree(p[s1]).query(p[s3], k=8); e = np.exp(-(dd / (.015 + dd[:, :1])) ** 2); e /= e.sum(1, keepdims=True); f = st(.755, .835, p[s3, 1])[:, None]; W[s3] = W[s3] * (1 - f) + (W[s1][o] * e[:, :, None]).sum(1) * f
    top = np.argsort(-W, 1)[:, :4]; v = np.take_along_axis(W, top, 1); v /= v.sum(1, keepdims=True); return np.where(v > 0, top, 0), v
def part(level):
    K = LV[level]; n = len(K['p']); b, w = weights(level); m = {'u': K['u'], 'b': b, 'w': w, 'k': K['k'], 'i': K['i'], 'd': np.zeros((n, 0))}; W = full({'p': K['p'], 'b': b, 'w': w}); m['p'] = unbend(X[:n], W, J); r = P3[:n]; near = np.minimum(np.linalg.norm((r - (B[7] + [-.012, -.085, .0])) / [1, 1, 1.25], axis=1), np.linalg.norm((r - (B[11] + [.012, -.085, .0])) / [1, 1, 1.25], axis=1)); g = (1 - st(.055, .125, near))[:, None] * (K['k'] == 1)[:, None]; m['p'] = m['p'] * (1 - g) + r * g; m['pit'] = g[:, 0]; m['posed'] = bend(m['p'], W, J); m['n'] = BP.smooth(m['p'], m['i']); return m
if __name__ == '__main__':
    out = {l: part(l) for l in (1, 2, 3)}
    for l, m in out.items(): print('level', l, len(m['p']), 'points', len(m['i']), 'faces; bent back', np.isfinite(m['p']).all(), 'y', m['p'][:, 1].min().round(3), m['p'][:, 1].max().round(3))
    pickle.dump(dict(parts=out, X=X, N=N, shade=shade, J=J), open('/tmp/cloth/parts.pkl', 'wb'))

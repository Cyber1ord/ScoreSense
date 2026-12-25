import sys, subprocess, time; sys.path.insert(0, '/tmp/cloth')
from pattern import *
t0 = time.time(); EDGE = float(sys.argv[1]) if len(sys.argv) > 1 else .006; b, P, T, W, K0, K, trunk = build(); p, k = K['p'], K['k']; print('pattern', len(p), len(K['i']), round(time.time() - t0, 1), 's')
q, first, w = weld(p); q = p[first].copy(); kk = np.zeros(len(q), int); sl = sleeve(K['u'])
np.maximum.at(kk, w, np.where(k == 3, 3, np.where(sl, 2, 1))); one_ = np.zeros(len(q), int); np.maximum.at(one_, w[(k == 1) & ~sl], 1); kk = np.where((kk == 2) & (one_ == 1), 1, kk)       # on the seam the shirt counts
q = outside(q, kk, P, T, W); Ht = w[K['i'][k[K['i'][:, 0]] == 3]]; hs = trimesh.Trimesh(q, Ht, process=False)
for _ in range(4):
    i = np.where((kk == 1) & (q[:, 1] < 1.0))[0]; c, d, f = trimesh.proximity.closest_point(hs, q[i]); n = hs.vertex_normals[Ht[f]].mean(1); n /= np.linalg.norm(n, axis=1, keepdims=True); s_ = ((q[i] - c) * n).sum(1); bad = (s_ < .004) & (d < .05); q[i[bad]] += n[bad] * (.004 - s_[bad])[:, None]
print('outside', round(time.time() - t0, 1), 's')
I = w[K['i']]; I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]; q0, I0, kk0 = q.copy(), I.copy(), kk.copy()
from even import even
from scipy.spatial import cKDTree
pp, tt, zz = [], [], []; base = 0
for z in (1, 3):
    J = I[(kk[I] == 3).all(1)] if z == 3 else I[~(kk[I] == 3).any(1)]; u_ = np.unique(J); new = np.full(len(q), -1); new[u_] = np.arange(len(u_)); x, t = even(q[u_], new[J], EDGE); _, o = cKDTree(q[u_]).query(x); pp.append(x); tt.append(t + base); zz.append(kk[u_][o]); base += len(x)
q, I, kk = np.concatenate(pp), np.concatenate(tt), np.concatenate(zz); print('even net', len(q), len(I), round(time.time() - t0, 1), 's')
E = ringof(I, np.arange(len(q))); ring = np.unique(E); ry = q[ring]
neck = ring[(ry[:, 1] > 1.45) & (abs(ry[:, 0]) < .12)]; waist = ring[(kk[ring] == 3) & (ry[:, 1] > .9)]; print('neck', len(neck), 'waist', len(waist), 'hem', ((kk[ring] == 1) & (ry[:, 1] < .9)).sum())
J1 = c = clip('stand')[0]; h, Q = c[:3], c[3:].reshape(22, 4).copy()
def about(ax, a): s = np.sin(a / 2); return np.array([ax[0] * s, ax[1] * s, ax[2] * s, np.cos(a / 2)])
def qm(a, b): x1, y1, z1, w1 = a; x2, y2, z2, w2 = b; return np.array([w1*x2+x1*w2+y1*z2-z1*y2, w1*y2-x1*z2+y1*w2+z1*x2, w1*z2+x1*y2-y1*x2+z1*w2, w1*w2-x1*x2-y1*y2-z1*z2])
ARMS = .24; Q[7] = qm(about((0, 0, 1), ARMS), Q[7]); Q[11] = qm(about((0, 0, 1), -ARMS), Q[11])
one = np.tile([0, 0, 0, 1.], (22, 1)); frames = []; Wp = {}
wn = np.zeros((len(q), 22)); # the collar moves with neck and chest, the waistband with the hips
for i in neck: d = np.linalg.norm(P - q[i], axis=1); o = np.argsort(d)[:6]; e = np.exp(-(d[o] / .03) ** 2) + 1e-9; wn[i] = (W[o] * e[:, None]).sum(0) / e.sum()
for i in waist: wn[i] = 0; wn[i, 0] = .5; wn[i, 1] = .5
pins = np.r_[neck, waist]; body, pinp, JJ = [], [], []
for f in range(FR):
    t = f / (FR - 1); t = t * t * (3 - 2 * t); J = joints(B[0] * (1 - t) + h * t, slerp(one, Q, t), B); body.append(bend(P, W, J)); pinp.append(bend(q[pins], wn[pins], J)); JJ.append(J)
mask = np.zeros(len(T), int); dom = W[T].sum(1); arm = dom[:, [7, 8, 9, 11, 12, 13]].sum(1) / 3; leg = dom[:, 14:].sum(1) / 3; mid = P[T].mean(1)
mask[(arm < .5) & (leg < .5)] |= 1; mask[arm >= .5] |= 2; mask[leg >= .5] |= 4
for s, j in ((1, 7), (-1, 11)): near = np.linalg.norm(mid - B[j], axis=1); mask[(near < .11) & (mid[:, 1] > B[j][1] - .01) & (mid[:, 0] * s > .1)] |= 3
for s, j, e_ in ((1, 7, 8), (-1, 11, 12)):                                           # deep in the armpit arm and trunk press against each other: there nothing pushes the cloth
    ax = B[e_] - B[j]; L = np.linalg.norm(ax); ax = ax / L; t_ = ((mid - B[j]) @ ax) / L; under = ((mid - B[j]) - ((mid - B[j]) @ ax)[:, None] * ax) @ np.array([-s * .7, -.7, 0]); mask[(mid[:, 0] * s > .1) & (t_ > -.35) & (t_ < .34) & (under > .032) & (arm > .25)] = 0
mask[mid[:, 1] > 1.60] = 0; keep = mask > 0
firm = np.ones(len(q)); dn = np.full(len(q), 9.)
d, _ = cKDTree(q[neck]).query(q); firm = np.where((kk == 1), 1 + 25 * (1 - st(.012, .022, d)), firm)
cuffs = ring[(kk[ring] == 2)]; hem = ring[(kk[ring] == 1) & (ry[:, 1] < .9)]; legs = ring[(kk[ring] == 3) & (ry[:, 1] < .7)]
for r_, much, wide in ((cuffs, 10, .016), (hem, 5, .014), (legs, 6, .016)): d, _ = cKDTree(q[r_]).query(q); firm = np.maximum(firm, 1 + much * (1 - st(wide * .7, wide * 1.2, d)))
seam = np.unique(np.r_[I[(kk[I] == 1).any(1) & (kk[I] == 2).any(1)].ravel()]); d, _ = cKDTree(q[seam]).query(q); free = ((kk == 2) & (d > .035)).astype(np.int32)
f = open('/tmp/cloth/in.bin', 'wb'); np.array([len(q), len(I), len(pins), len(P), keep.sum(), FR], '<i4').tofile(f)
q.astype('<f4').tofile(f); I.astype('<i4').tofile(f); kk.astype('<i4').tofile(f); firm.astype('<f4').tofile(f); free.astype('<i4').tofile(f); pins.astype('<i4').tofile(f); np.array(pinp).astype('<f4').tofile(f); T[keep].astype('<i4').tofile(f); mask[keep].astype('<i4').tofile(f); np.array(body).astype('<f4').tofile(f); f.close()
np.savez('/tmp/cloth/setup.npz', q=q, I=I, kk=kk, w=w, J=np.array(JJ), Pe=body[-1], T=T, first=first, neck=neck, waist=waist, wn=wn, q0=q0, I0=I0, kk0=kk0)
import pickle; pickle.dump((K0, K), open('/tmp/cloth/kits.pkl', 'wb')); print('ready', round(time.time() - t0, 1), 's')

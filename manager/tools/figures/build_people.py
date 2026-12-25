# From the raw parts to what the engine reads: the shirt hangs loose, the cloth gets four times the faces, every point knows how much sky it sees.
import numpy as np, json, struct, sys, trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
R = '/tmp/gd/people/'; OUT = '/home/claude/sports-prediction-app/manager/people/'; PIC = '/home/claude/match-simulator-src/godot/raw/'
BIND = (lambda b: np.array(json.loads(b[4:4 + struct.unpack('<I', b[:4])[0]])['bind']))(open(OUT + 'moves.bin', 'rb').read())
L = lambda n: {k: v for k, v in np.load(R + n + '.npz').items()}
st = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
norm = lambda x: x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)


def smooth(P, T):
    """light at the points: average of the faces around, also across the seams of the picture"""
    F = P[T]; fn = np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]); _, same = np.unique(np.round(P, 4), axis=0, return_inverse=True); same = same.ravel()
    N = np.zeros((same.max() + 1, 3)); np.add.at(N, same[T].ravel(), np.repeat(fn, 3, 0)); return norm(N[same])


def finer(m, times=1, bend=.62):
    """every face becomes four, and the new points bulge out the way the light says the surface is round"""
    for _ in range(times):
        P, N, T = m['p'], m['n'], m['i']; e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1); E, k = np.unique(e, axis=0, return_inverse=True); k = k.ravel().reshape(3, -1) + len(P); a, b = E.T
        mid = (P[a] + P[b]) / 2; pa = mid - ((mid - P[a]) * N[a]).sum(1, keepdims=True) * N[a]; pb = mid - ((mid - P[b]) * N[b]).sum(1, keepdims=True) * N[b]
        W = np.zeros((len(P), 22)); np.put_along_axis(W, m['b'].astype(int), m['w'], 1); W2 = (W[a] + W[b]) / 2; top = np.argsort(-W2, 1)[:, :4]; w = np.take_along_axis(W2, top, 1); w /= w.sum(1, keepdims=True)
        m = dict(p=np.r_[P, mid * (1 - bend) + (pa + pb) / 2 * bend], n=np.r_[N, norm(N[a] + N[b])], u=np.r_[m['u'], (m['u'][a] + m['u'][b]) / 2], b=np.r_[m['b'], np.where(w > 0, top, 0)], w=np.r_[m['w'], w], k=np.r_[m['k'], m['k'][a]],
                 i=np.concatenate([np.c_[T[:, 0], k[0], k[2]], np.c_[k[0], T[:, 1], k[1]], np.c_[k[2], k[1], T[:, 2]], np.c_[k[0], k[1], k[2]]]), d=np.zeros((len(P) + len(E), 0)))
    return m


def loose(m):
    """the shirt comes out of the shorts and hangs over them (as loose.py, for the finer cloth)"""
    P, K, B, W = m['p'].copy(), m['k'], m['b'].astype(int).copy(), m['w'].copy(); S = np.where(K == 1)[0]; H = np.where(K == 3)[0]; CZ = .022; Y1, Y0, YH = 1.10, P[S][:, 1].min(), .866
    pol = lambda p: (np.arctan2(p[:, 2] - CZ, p[:, 0]), np.hypot(p[:, 0], p[:, 2] - CZ))
    def ring(p, q, order=4):
        a, r = pol(p); g = np.linspace(-np.pi, np.pi, 49); v = np.array([np.quantile(r[w], q) if (w := np.abs(np.angle(np.exp(1j * (a - x)))) < .32).any() else np.nan for x in g]); v = np.where(np.isnan(v), np.nanmean(v), v)
        F = lambda x: np.stack([np.ones_like(x)] + [f(k * x) for k in range(1, order + 1) for f in (np.cos, np.sin)], 1); c = np.linalg.lstsq(F(g), v, rcond=None)[0]; return lambda x: F(x) @ c
    hip = ring(P[H][(P[H][:, 1] > .80) & (P[H][:, 1] < .95)], .95); waist = ring(P[S][(P[S][:, 1] > 1.05) & (P[S][:, 1] < 1.17)], .6); a, r = pol(P[S]); y = P[S][:, 1]; t = np.clip((Y1 - y) / (Y1 - Y0), 0, 1)
    goal = waist(a) * (1 - st(0, 1, t)) + (hip(a) + .017 + .0055 * np.sin(9 * a + .6) * t + .004 * np.sin(5 * a) * t) * st(0, 1, t); rn = r + (goal - r) * np.clip(t * 2.4, 0, 1); yn = np.where(t > 0, Y1 - (Y1 - y) * (Y1 - YH) / (Y1 - Y0), y); yn = yn + .006 * np.cos(2 * a) * st(.6, 1, t) - .010 * st(.6, 1, t) * (np.sin(a) < 0)
    P[S, 0] = np.where(t > 0, np.cos(a) * rn, P[S, 0]); P[S, 2] = np.where(t > 0, CZ + np.sin(a) * rn, P[S, 2]); P[S, 1] = yn; full = lambda i: np.bincount(B[i], W[i], 22)
    for i, ti in zip(S, t):
        s = float(st(.35, 1., np.array(ti)))
        if s <= 0: continue
        d = np.linalg.norm(P[H] - P[i], axis=1); o = np.argsort(d)[:4]; q = np.exp(-(d[o] / .04) ** 2) + 1e-6; w = (1 - s) * full(i) + s * sum(full(j) * x for j, x in zip(H[o], q)) / q.sum(); z = np.argsort(-w)[:4]; v = w[z] / w[z].sum(); B[i] = np.where(v > 0, z, 0); W[i] = v
    I = m['i'][~((K[m['i'][:, 0]] == 3) & (P[m['i']][:, :, 1].min(1) > .915))]; used = np.unique(I); new = np.full(len(P), -1); new[used] = np.arange(len(used))
    m = dict(p=P[used], u=m['u'][used], b=B[used], w=W[used], k=K[used], i=new[I], d=np.zeros((len(used), 0)))
    s = m['k'] == 3; q = m['p'][s]; f = 1 - .16 * st(.855, .905, q[:, 1]); q[:, 0] *= f; q[:, 2] = CZ + (q[:, 2] - CZ) * f; m['p'][s] = q       # what of the shorts is under the shirt gets narrower, so it never comes through
    for side, a, b in ((1, 15, 16), (-1, 19, 20)):                                                                     # the sock grips the calf at its top
        s = np.where((m['k'] == 4) & (m['p'][:, 0] * side > 0) & (m['p'][:, 1] > .395))[0]; q = m['p'][s]; t = ((q[:, 1] - BIND[b][1]) / (BIND[a][1] - BIND[b][1]))[:, None]; c = BIND[b] + (BIND[a] - BIND[b]) * t; f = 1 - .115 * st(.395, .45, q[:, 1]); q[:, 0] = c[:, 0] + (q[:, 0] - c[:, 0]) * f; q[:, 2] = c[:, 2] + (q[:, 2] - c[:, 2]) * f; m['p'][s] = q
    m['n'] = smooth(m['p'], m['i']); return m


def gussets(m):
    """four small triangles under the arms belong to the shirt, not to the sleeves"""
    U, I, K = m['u'], m['i'], m['k']; c = np.c_[U[:, 0], 1 - U[:, 1]][I].mean(1); f = (K[I[:, 0]] == 2) & (abs(c[:, 0] - .5) < .138) & ((abs(c[:, 1] - .3155) < .012) | (abs(c[:, 1] - .602) < .012)); m['k'][np.unique(I[f])] = 1; return m


def round_edges(m):
    """collar, sleeve ends and hem run in even curves: every open edge is smoothed along itself"""
    P, T = m['p'], m['i']; q, w = np.unique(np.round(P, 5), axis=0, return_inverse=True); w = w.ravel(); e = np.sort(np.concatenate([w[T][:, [0, 1]], w[T][:, [1, 2]], w[T][:, [2, 0]]]), 1); e = e[e[:, 0] != e[:, 1]]; E, c = np.unique(e, axis=0, return_counts=True); E = E[c == 1]; at = {}
    for a, b in E: at.setdefault(a, []).append(b); at.setdefault(b, []).append(a)
    at = {k: v for k, v in at.items() if len(v) == 2}; ks = np.array(list(at)); nb = np.array([at[k] for k in ks]); Q = q.astype(float).copy(); keep = q.copy()
    for step in range(24): f = .5 if step % 2 == 0 else -.52; Q[ks] += f * ((Q[nb[:, 0]] + Q[nb[:, 1]]) / 2 - Q[ks])                          # there and back again: the bumps go, the size stays
    d = np.zeros_like(Q); d[ks] = Q[ks] - keep[ks]; print('   edges moved up to', round(float(np.linalg.norm(d, axis=1).max() * 1000), 1), 'mm'); m['p'] = P + d[w]; return m


def bare(m, kit):
    """arms only from a little inside the sleeve, legs only from under the shorts to a little inside the socks"""
    P, I = m['p'], m['i']; B = BIND; keep = np.zeros(len(I), bool); S = kit['p'][kit['k'] == 2]
    for side, a, b in ((1, 7, 8), (-1, 11, 12)):
        ax = B[b] - B[a]; l = np.linalg.norm(ax); ax = ax / l; t = lambda q: (q - B[a]) @ ax; end = t(S[S[:, 0] * side > 0]).max(); f = P[I]; keep |= (f[:, :, 0].mean(1) * side > .19) & (t(f).max(1) > end - .045) & (f[:, :, 1].mean(1) > .62)
    y = P[I][:, :, 1]; keep |= (np.abs(P[I][:, :, 0]).mean(1) < .19) & (y.max(1) > .452) & (y.min(1) < .74) & (y.mean(1) < .76); I = I[keep]; used = np.unique(I); new = np.full(len(P), -1); new[used] = np.arange(len(used)); return {**{k: m[k][used] for k in 'pubwknd'}, 'i': new[I]}


def neck(h, kit):
    """the lower edge of the neck goes under the shirt all around and moves with it"""
    P, I, K = kit['p'], kit['i'], kit['k']
    def edge(p, i):
        q, w = np.unique(np.round(p, 4), axis=0, return_inverse=True); w = w.ravel(); e = np.sort(np.concatenate([w[i][:, [0, 1]], w[i][:, [1, 2]], w[i][:, [2, 0]]]), 1); e = e[e[:, 0] != e[:, 1]]; E, c = np.unique(e, axis=0, return_counts=True); s = np.zeros(len(q), bool); s[E[c == 1].ravel()] = True; return s[w]
    top = np.where(edge(P, I[K[I[:, 0]] == 1]) & (K == 1) & (P[:, 1] > 1.38) & (abs(P[:, 0]) < .12))[0]; ang = lambda p: np.arctan2(p[:, 2] - .004, p[:, 0]); ra = ang(P[top]); p = h['p']; low = np.where(edge(p, h['i'][np.isin(h['k'][h['i'][:, 0]], (6,))]) & (h['k'] == 6) & (p[:, 1] < 1.6) & (abs(p[:, 0]) < .13))[0]
    # the collar's edge all around: how high and how wide. What of the neck is lower than that must be narrower, otherwise it comes through the cloth in teeth
    mid = np.array([P[top][:, 0].mean(), P[top][:, 2].mean()]); at = lambda q: np.arctan2(q[:, 2] - mid[1], q[:, 0] - mid[0]); ta = at(P[top]); tr = np.hypot(P[top][:, 0] - mid[0], P[top][:, 2] - mid[1])
    def edge_at(q): w = np.exp(-(np.abs(np.angle(np.exp(1j * (at(q)[:, None] - ta[None])))) / .12) ** 2) + 1e-9; w /= w.sum(1, keepdims=True); return w @ P[top][:, 1], w @ tr
    skin_ = np.where((h['k'] == 6) & (p[:, 1] < 1.56) & (abs(p[:, 0]) < .2))[0]; y, rad = edge_at(p[skin_]); r0 = np.hypot(p[skin_, 0] - mid[0], p[skin_, 2] - mid[1]); f = np.where(r0 > rad * .978, 1 + (rad * .978 / np.maximum(r0, 1e-6) - 1) * st(0, 1, (y + .016 - p[skin_, 1]) / .016), 1)
    p[skin_, 0] = mid[0] + (p[skin_, 0] - mid[0]) * f; p[skin_, 2] = mid[1] + (p[skin_, 2] - mid[1]) * f
    a = ang(p[low]); r = top[np.abs(np.angle(np.exp(1j * (a[:, None] - ra[None])))).argmin(1)]; y, rad = edge_at(p[low]); a = at(p[low]); p[low] = np.stack([mid[0] + rad * .972 * np.cos(a), np.minimum(y - .022, p[low][:, 1]), mid[1] + rad * .972 * np.sin(a)], 1)
    h['b'] = h['b'].astype(int); h['b'][low] = kit['b'][r]; h['w'][low] = kit['w'][r]; h['d'][low] = 0; return h


SHELLS = 9
def hair(h, j):
    """the hair as nine thin layers above the head: points with much hair stand up further. Colour = (shade, how much hair, which layer)"""
    from PIL import Image
    mask = np.asarray(Image.open(PIC + f'h{j:02d}_c.png').split()[3]).astype(float) / 255; S = len(mask); T = h['i'][np.isin(h['k'][h['i'][:, 0]], (6,))]; w = mask[np.clip(((1 - h['u'][:, 1]) * S).astype(int), 0, S - 1), np.clip((h['u'][:, 0] * S).astype(int), 0, S - 1)]
    T = T[w[T].mean(1) > .04]
    if not len(T): return None
    used = np.unique(T); new = np.full(len(w), -1); new[used] = np.arange(len(used)); T = new[T]; n = len(used); P = {k: np.concatenate([h[k][used]] * SHELLS) for k in ('p', 'n', 'u', 'b', 'w', 'k', 'd')}; lv = np.repeat((np.arange(SHELLS) + 1) / SHELLS, n)
    return {**P, 'c': np.c_[np.tile(h['c'][used, 0], SHELLS), np.tile(w[used], SHELLS), lv, np.ones(len(lv))], 'i': np.concatenate([T + s * n for s in range(SHELLS)])}


rng = np.random.default_rng(3); q = rng.random((150, 2)); D = np.stack([np.sqrt(q[:, 0]) * np.cos(2 * np.pi * q[:, 1]), np.sqrt(q[:, 0]) * np.sin(2 * np.pi * q[:, 1]), np.sqrt(1 - q[:, 0])], 1)
def sky(m, others, reach=.55):
    """how open every point is to the light around it, 0 to 1"""
    v = [m] + others; n = np.cumsum([0] + [len(x['p']) for x in v]); tri = trimesh.Trimesh(np.concatenate([x['p'] for x in v]), np.concatenate([x['i'] + o for x, o in zip(v, n)]), process=False); ray = RayMeshIntersector(tri)
    N = m['n']; t = norm(np.cross(N, np.where(abs(N[:, :1]) > .8, [[0, 1., 0]], [[1., 0, 0]]))); b = np.cross(N, t); dirs = t[:, None] * D[None, :, :1] + b[:, None] * D[None, :, 1:2] + N[:, None] * D[None, :, 2:]; org = np.repeat(m['p'] + N * .0025, len(D), 0); dv = dirs.reshape(-1, 3)
    loc, idx, _ = ray.intersects_location(org, dv, multiple_hits=False); hit = np.zeros(len(org)); d = np.linalg.norm(loc - org[idx], axis=1); hit[idx] = np.clip(1 - d / reach, 0, 1) ** .7; return 1 - hit.reshape(-1, len(D)).mean(1)


def across(m):
    """the direction in which the picture runs to the right, at every point: needed for the relief"""
    P, T, N = m['p'], m['i'], m['n']; U = np.c_[m['u'][:, 0], 1 - m['u'][:, 1]]; e1, e2 = P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]; a, b = U[T[:, 1]] - U[T[:, 0]], U[T[:, 2]] - U[T[:, 0]]; det = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    f = np.where(abs(det) > 1e-12, 1 / np.where(abs(det) > 1e-12, det, 1), 0)[:, None]; tu, tv = (e1 * b[:, 1:] - e2 * a[:, 1:]) * f, (e2 * a[:, :1] - e1 * b[:, :1]) * f; area = np.linalg.norm(np.cross(e1, e2), axis=1, keepdims=True); A, B = np.zeros_like(P), np.zeros_like(P)
    for k in range(3): np.add.at(A, T[:, k], norm(tu) * area); np.add.at(B, T[:, k], norm(tv) * area)
    A = norm(A - N * (A * N).sum(1, keepdims=True)); bad = np.linalg.norm(A, axis=1) < .5; A[bad] = norm(np.cross(N[bad], [0, 1., .01])); return np.c_[A, np.where((np.cross(N, A) * B).sum(1) < 0, -1., 1.)]


def write(name, m, extra=None):
    n = len(m['p']); blobs = [('p', m['p'].astype('<f4')), ('n', m['n'].astype('<f4')), ('t', across(m).astype('<f4')), ('u', np.c_[m['u'][:, 0], 1 - m['u'][:, 1]].astype('<f4')), ('b', m['b'].astype('<i4')), ('w', (m['w'] / m['w'].sum(1, keepdims=True)).astype('<f4')), ('c', m['c'].astype('<f4')), ('i', m['i'][:, [0, 2, 1]].astype('<i4'))]
    for k, x in (('j', 'mid'), ('f', 'far')):                                          # simpler versions made of the same points
        if x in m: blobs.append((k, m[x][:, [0, 2, 1]].astype('<i4')))
    if 'place' in m: blobs.append(('v', m['place'].astype('<f4')))
    if m['d'].shape[1]: blobs += [('d', m['d'].astype('<f4').reshape(n, -1, 3).transpose(1, 0, 2)), ('dn', m['dn'].astype('<f4'))]
    head, body, at = {'points': n, 'faces': len(m['i']), **(extra or {})}, b'', 0
    for k, a in blobs: b = np.ascontiguousarray(a).tobytes(); head[k] = [at, len(b)]; body += b; at += len(b)
    h = json.dumps(head).encode(); h += b' ' * (-len(h) % 4); open(OUT + name + '.bin', 'wb').write(struct.pack('<I', len(h)) + h + body); print(name, n, 'points', len(m['i']), 'faces', (len(h) + len(body)) // 1024, 'KB')


if __name__ == '__main__':
    kit = gussets(loose(L('kit'))); base = {**kit, 'p': kit['p'].copy()}; kit = round_edges(finer(kit)); kit['n'] = smooth(kit['p'], kit['i']); skin = bare(L('skin'), kit); boots = finer(L('boots')); boots['n'] = smooth(boots['p'], boots['i']); boots['u'] = np.c_[(boots['u'][:, 0] - .205) / .59, boots['u'][:, 1] / .275]
    h0 = neck(L('head00'), base); parts = [kit, skin, boots, h0]
    q = skin['d'].reshape(len(skin['p']), -1, 3); n0 = smooth(skin['p'], skin['i']); skin['dn'] = np.stack([smooth(skin['p'] + q[:, s], skin['i']) - n0 for s in range(q.shape[1])])
    for n, m in (('kit', kit), ('skin', skin), ('boots', boots)) if len(sys.argv) < 2 else ():
        s = {**m, 'p': m['p'] + q[:, 1], 'n': norm(n0 + skin['dn'][1])} if n == 'skin' else m                            # the shade between the fingers is measured on the open hand
        m['c'] = np.c_[sky(s, [x for x in parts if x is not m]), m['k'] / 10., np.zeros((len(m['p']), 1)), np.ones(len(m['p']))]; write(n, m)
    for j in ([int(x) for x in sys.argv[1].split(',')] if len(sys.argv) > 1 else range(24)):
        h = neck(L(f'head{j:02d}'), base); h['n'][h['k'] != 7] = smooth(h['p'], h['i'][h['k'][h['i'][:, 0]] != 7])[h['k'] != 7]; t7 = h['k'] == 7; h['n'][t7] = norm(h['p'][t7] - np.array([0, 1.665, -.005])); q = h['d'].reshape(len(h['p']), -1, 3); shut = {**h, 'i': h['i'][h['k'][h['i'][:, 0]] != 7]}; ao = sky(shut, [kit]); lip = (h['k'] == 6) & (np.linalg.norm(q[:, 0], axis=1) > .002) & (abs(h['p'][:, 0]) < .036) & (h['p'][:, 2] > .085); ao = np.where(lip, np.maximum(ao, .9 * sky({**shut, 'p': h['p'] + q[:, 0]}, [kit])), ao)  # the lips are pressed together in the photograph: what lies between them is measured on the laughing mouth
        live = h['i'][h['k'][h['i'][:, 0]] != 7]
        h['dn'] = np.stack([np.where((h['k'] == 7)[:, None], 0, smooth(h['p'] + q[:, s], live) - h['n']) for s in range(q.shape[1])]); h['c'] = np.c_[ao, h['k'] / 10., np.zeros((len(ao), 1)), np.ones(len(ao))]; o = np.argsort(h['k'][h['i'][:, 0]] == 7, kind='stable'); h['i'] = h['i'][o]; write(f'head{j:02d}', h, {'tufts': int((h['k'][h['i'][:, 0]] == 7).sum())}); f = hair(h, j)
        if f: f['d'] = np.zeros((len(f['p']), 0)); write(f'hair{j:02d}', f, {'layers': SHELLS})

# The men of the manager game in full detail: 24 heads with ten expressions, a trained body, and the kit as finer cloth.
# Runs inside Blender's Python (/tmp/bl/bin/python). Writes one .npz for each part to /tmp/gd/people
import bpy, bmesh, sys, os, numpy as np
sys.path.insert(0, '/tmp/sim4')
import mesh as Q
from skel import *
A = '/tmp/look/Microsoft-Rocketbox/Assets/Avatars/'
OUT = '/tmp/gd/people/'
HEADS = [l.split() for l in open('/tmp/gd/want.txt') if l.strip()]
two = lambda n, w: {n + 'Left': w, n + 'Right': w}
MIX = {                                                                              # tried out on a sheet of faces in the light of the match (tools/faces.gd), not one by one
    'laugh': {'HB_07_MouthSmile': .85, 'AU_12_LipCornerPuller': .5, 'AU_06_CheekRaiser': 1.0, 'AK_25_JawOpen': .40, 'AK_03_BrowInnerUp': .2, 'AK_04_BrowOuterUpLeft': .3, 'AK_05_BrowOuterUpRight': .3},
    'smile': {'AU_12_LipCornerPuller': .9, 'HB_07_MouthSmile': .5, 'AU_06_CheekRaiser': 1.0, 'AU_10_UpperLipRaiser': .25},
    'sad': {'AU_15_LipCornerDepressor': .8, 'AU_01_InnerBrowRaiser': .8, 'AU_17_ChinRaiser': .4, 'AU_41_LidDroop': .35, 'AU_24_LipPressor': .3},
    'shut': {'AK_09_EyeBlinkLeft': 1., 'AK_10_EyeBlinkRight': 1.},
    'breathe': {'AU_25_LipsPart': .55, 'AU_26_JawDrop': .45, 'AK_32_MouthFunnel': .10},
    'effort': {'AU_04_BrowLowerer': .45, 'AU_07_LidTightener': .5, 'AU_25_LipsPart': .5, 'AU_20_LipStretcher': .35, 'AU_26_JawDrop': .25},
    'raise': {'AK_03_BrowInnerUp': 1., 'AK_04_BrowOuterUpLeft': 1., 'AK_05_BrowOuterUpRight': 1.},
    'left': {'AK_15_EyeLookOutLeft': 1., 'AK_14_EyeLookInRight': 1.},
    'right': {'AK_13_EyeLookInLeft': 1., 'AK_16_EyeLookOutRight': 1.},
    'down': {'AK_11_EyeLookDownLeft': 1., 'AK_12_EyeLookDownRight': 1.}}
NAMES = list(MIX)
CALM = {'AU_12_LipCornerPuller': .30, 'AU_06_CheekRaiser': .16, 'AU_24_LipPressor': .20, 'AU_07_LidTightener': .06}     # at rest: a calm face with a shut mouth, the corners a little up


def smooth(P, T, sharp=.25):
    """normals at the corners: average of the neighbouring faces, also across the seams of the picture"""
    F = P[T]; fn = np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]); un = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    _, same = np.unique(np.round(P, 4), axis=0, return_inverse=True); same = same.ravel()
    N = np.zeros((same.max() + 1, 3)); np.add.at(N, same[T].ravel(), np.repeat(fn, 3, 0)); N = N[same]
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def collect(objects):
    """[(object, part)] -> arrays with one vertex for every different corner"""
    P, U, W, K, D, N, T = [], [], [], [], [], [], []
    base = 0
    for c, part in objects:
        me = c.data; me.calc_loop_triangles(); M4 = np.array(c.matrix_world); uv = me.uv_layers[0].data; gi = {g.index: Q.target(g.name) for g in c.vertex_groups}
        V = (np.c_[np.array([v.co[:] for v in me.vertices]), np.ones(len(me.vertices))] @ M4.T)[:, :3] @ M.T
        R = M4[:3, :3] @ np.diag(1 / np.linalg.norm(M4[:3, :3], axis=0)); wt = np.zeros((len(V), 22))
        for i, v in enumerate(me.vertices):
            for g in v.groups:
                if g.group in gi: wt[i, gi[g.group]] += g.weight
        wt /= np.maximum(wt.sum(1, keepdims=True), 1e-9)
        dd = None
        if 'd0' in me.attributes:
            nd = sum(a.name[0] == 'd' and a.name[1:].isdigit() for a in me.attributes); dd = np.zeros((nd, len(V) * 3), np.float32)
            for q in range(nd): me.attributes[f'd{q}'].data.foreach_get('vector', dd[q])
            dd = dd.reshape(nd, len(V), 3).transpose(1, 0, 2).reshape(len(V), -1)
        cn = np.array([x.vector[:] for x in me.corner_normals]) @ R.T @ M.T; flip = np.linalg.det(M4[:3, :3]) < 0; seen = {}
        for t in me.loop_triangles:
            tri = []
            for l in (list(t.loops)[::-1] if flip else list(t.loops)):
                v = me.loops[l].vertex_index; k = (v, round(uv[l].uv.x, 5), round(uv[l].uv.y, 5))
                if k not in seen:
                    seen[k] = base + len(seen); P.append(V[v]); U.append(uv[l].uv[:]); W.append(wt[v]); K.append(part); N.append(cn[l]); D.append(dd[v] if dd is not None else [])
                tri.append(seen[k])
            T.append(tri)
        base = len(P)
    P, U, W, K, N, T = map(np.array, (P, U, W, K, N, T)); top = np.argsort(-W, axis=1)[:, :4]; w = np.take_along_axis(W, top, 1); w /= w.sum(1, keepdims=True)
    return dict(p=P, u=U, b=np.where(w > 0, top, 0), w=w, k=K, n=N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9), i=T, d=np.array(D) if len(D) and len(D[0]) else np.zeros((len(P), 0)))


def calm(d, link, uv):
    """inside the mouth every point moves with the points it is joined to"""
    inside = np.where((uv[:, 0] < .2) & (uv[:, 1] < .38))[0]; near = {i: [] for i in inside}
    for a, b in link:
        if a in near: near[a].append(b)
        if b in near: near[b].append(a)
    out = d.copy(); n = 0
    for i, w in near.items():
        if len(w) > 2:
            m = np.median(d[w], 0)
            if np.linalg.norm(d[i] - m) > .0028: out[i] = m; n += 1
    return out


def face(f):
    n = f.split('/')[1]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=A + f + '/Export/' + n + '_facial.fbx', automatic_bone_orientation=False)
    o = [x for x in bpy.data.objects if x.type == 'MESH'][0]; me = o.data; kb = me.shape_keys.key_blocks; nv = len(me.vertices)
    def co(b): a = np.zeros(nv * 3); b.data.foreach_get('co', a); return a.reshape(-1, 3)
    base = co(kb[0]); R = np.array(o.matrix_world)[:3, :3]; D = []; uv = np.zeros((nv, 2)); uv[[l.vertex_index for l in me.loops]] = [x.uv[:] for x in me.uv_layers[0].data]
    link = np.zeros((len(me.edges), 2), int); me.edges.foreach_get('vertices', link.ravel()) if False else None; link = np.array([e.vertices[:] for e in me.edges])
    other = np.c_[1 - uv[:, 0], uv[:, 1]]; twin = np.concatenate([((other[q:q + 500, None] - uv[None]) ** 2).sum(2).argmin(1) for q in range(0, nv, 500)]); X = R.T @ np.diag([-1., 1, 1]) @ R / (np.linalg.norm(R[0]) ** 2)                       # the point on the other half of the face; and what is left there is right here
    for m in NAMES:
        d = np.zeros((nv, 3))
        for k, w in MIX[m].items():
            if w and k in kb:
                if k.endswith('Left') and m not in ('left', 'right') and k[6:-4] + 'Right' in ''.join(MIX[m]): continue                     # the two halves of these faces were not made alike: the better half serves for both
                e = w * (co(kb[k]) - base); d += e + (e[twin] @ X.T if k.endswith('Right') and m not in ('left', 'right') else 0)
            elif w: print('   no', k)
        D.append(calm(d @ R.T @ M.T, link, uv))
    base = base + sum(w * (co(kb[k]) - co(kb[0])) for k, w in CALM.items() if k in kb)
    D = np.concatenate(D, 1); o.shape_key_clear(); me.vertices.foreach_set('co', base.ravel()); me.update()
    for q in range(len(NAMES)): me.attributes.new(f'd{q}', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', D[:, 3 * q:3 * q + 3].astype(np.float32).ravel())
    return o


def head(f, code):
    o = face(f); names = [s.material.name for s in o.material_slots]; hm = [i for i, s in enumerate(names) if s.endswith('_head')][0]; om = [i for i, s in enumerate(names) if s.endswith('_opacity')]
    inside = lambda u, v: u < .2 and v < .38 and not (v > .271 and u > .109)
    c = Q.keep(o, lambda m, u, v: m == hm and v > .262 and not (u < .112 and v < .375)); collar(c)
    X = [(c, 6), (Q.keep(o, lambda m, u, v: m == hm and .203 < u < .33 and v < .128), 9), (Q.keep(o, lambda m, u, v: m == hm and inside(u, v)), 8)]
    if code in ('m300', 'm006'): X.append((Q.keep(o, lambda m, u, v: m == hm and v <= .37 and u > .335 or (m == hm and code == 'm300' and .119 < u < .36 and .13 < v < .262)), 6))
    if om: X.append((Q.keep(o, lambda m, u, v: m == om[0]), 7))
    r = collect(X); print('  ', code, len(r['p']), 'points', len(r['i']), 'faces', {int(k): int((r['k'][r['i'][:, 0]] == k).sum()) for k in np.unique(r['k'])}, 'moves up to', {n: round(float(np.abs(r['d'][:, 3 * j:3 * j + 3]).max() * 1000), 1) for j, n in enumerate(NAMES)}); return r


def collar(c, drop=.075):
    """the neck goes on under the shirt, wider than it is, so that no gap shows beside it"""
    bm = bmesh.new(); bm.from_mesh(c.data); W = c.matrix_world; Wi = W.inverted(); e = [x for x in bm.edges if x.is_boundary and all((W @ v.co).z < 1.60 for v in x.verts)]
    for v in [g for g in bmesh.ops.extrude_edge_only(bm, edges=e)['geom'] if isinstance(g, bmesh.types.BMVert)]:
        p = W @ v.co; p.z -= drop; p.x *= 1.26; p.y = (p.y - .012) * 1.16 + .012; v.co = Wi @ p
    bm.to_mesh(c.data); bm.free()


BEND = [[14, 16, 14], [24, 34, 20], [28, 38, 22], [32, 42, 24], [36, 46, 26]]        # degrees at the three joints of thumb and fingers when k = 1
def fingers(o, arm, k, spread=0.):
    """where every point of the hands goes when all fingers bend by k towards the palm (0 = flat, 1.6 = fist)"""
    W = np.array(o.matrix_world); V = (np.c_[np.array([v.co[:] for v in o.data.vertices]), np.ones(len(o.data.vertices))]) @ W.T; gi = {g.index: g.name for g in o.vertex_groups}; J = lambda b: np.array(arm.matrix_world @ arm.data.bones['Bip01 ' + b].head_local); Mx = {}
    def turn(ax, a, p): ax = ax / np.linalg.norm(ax); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]]); T = np.eye(4); T[:3, :3] = np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K; T[:3, 3] = p - T[:3, :3] @ p; return T
    for s in 'LR':
        side = 1 if J(s + ' Hand')[0] > 0 else -1; along = J(s + ' Finger2') - J(s + ' Hand'); across = J(s + ' Finger1') - J(s + ' Finger4'); palm = np.cross(along, across); palm /= np.linalg.norm(palm); palm *= np.sign(palm @ np.array([-side, 0, -.8]))   # the palm looks to the thigh
        for f in range(5):
            m = np.eye(4); tip = J(f'{s} Finger{f}2') - J(f'{s} Finger{f}')
            ax = np.cross(tip, palm) if f else np.cross(tip, palm * .55 - across / np.linalg.norm(across) * .85)                                                                          # turning about it takes the tip to the palm
            if f and spread: m = turn(palm, np.radians(spread * (f - 2.4) * side), J(f'{s} Finger{f}'))
            for q, seg in enumerate(('', '1', '2')): m = m @ turn(ax, np.radians(BEND[f][q]) * k, J(f'{s} Finger{f}{seg}')); Mx[f'Bip01 {s} Finger{f}{seg}'] = m.copy()
    out = np.zeros((len(V), 4)); tot = np.zeros(len(V))
    for i, v in enumerate(o.data.vertices):
        for g in v.groups: m = Mx.get(gi[g.group]); out[i] += g.weight * (m @ V[i] if m is not None else V[i]); tot[i] += g.weight
    return (out / tot[:, None]) @ np.linalg.inv(W).T


def hands(o, arm):
    """at rest the hands hang loose; two shapes on top of that: closed and wide open"""
    rest, shut, wide = fingers(o, arm, .62)[:, :3], fingers(o, arm, 1.55)[:, :3], fingers(o, arm, -.10, 5.)[:, :3]; R = np.array(o.matrix_world)[:3, :3]; o.data.vertices.foreach_set('co', rest.ravel()); o.data.update()
    for q, d in enumerate((shut - rest, wide - rest)): o.data.attributes.new(f'd{q}', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', (d @ R.T @ M.T).astype(np.float32).ravel())


def body():
    """arms and legs of the trained man, bare; the kit and the boots of the footballer"""
    o, arm = Q.load('Professions/Sports_Male_01'); hands(o, arm); m21 = [i for i, s in enumerate(o.material_slots) if s.material.name.endswith('_body')][0]
    arms = Q.keep(o, lambda m, u, v: m == m21 and v < .545 and (u < .312 or u > .688)); legs = Q.keep(o, lambda m, u, v: m == m21 and .54 < v < .872 and (u < .305 or u > .695))
    skin = collect([(arms, 0), (legs, 0)]); print('   skin', len(skin['p']), len(skin['i']))
    o, arm = Q.load('Professions/Sports_Male_02'); Q.curl(o, arm); ins = lambda u, v, a: a[0] <= u <= a[1] and a[2] <= v <= a[3]
    def part(boxes, pid, zr=None): return Q.keep(o, lambda m, u, v: m == 0 and any(ins(u, v, b) for b in boxes), zr), pid
    kit = [part([(.355, .645, .19, .892)], 1, (.8, 2)), part([(.262, .398, .395, .698), (.602, .742, .395, .698), (.655, .68, .6985, .92), (.322, .348, .6985, .92)], 2), part([(0, .28, .7945, 1), (.72, 1, .7945, 1), (.292, .316, .7, .98), (.684, .708, .7, .98)], 3), part([(0, .258, .46, .672), (.742, 1, .46, .672)], 4)]
    boots = Q.keep(o, lambda m, u, v: m == 0 and (.21 <= u <= .392 or .608 <= u <= .79) and v < .275 and not ((.284 < u < .316 or .684 < u < .716) and v < .0325), (-1, .2))
    K = collect(kit); B = collect([(boots, 5)]); print('   kit', len(K['p']), len(K['i']), 'boots', len(B['p']), len(B['i'])); return skin, K, B


if __name__ == '__main__':
    pick = [int(x) for x in sys.argv[1:]]
    if not pick:
        for n, r in zip(('skin', 'kit', 'boots'), body()): np.savez(OUT + n + '.npz', **r)
    for j, (f, c) in enumerate(HEADS):
        if pick and j not in pick: continue
        np.savez(OUT + f'head{j:02d}.npz', **head(f, c))

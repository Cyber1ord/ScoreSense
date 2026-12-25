"""the bare trained body as points, triangles and joints: what the cloth falls on (Blender's Python)"""
import sys; sys.path.insert(0, '/tmp/cloth'); sys.path.insert(0, '/tmp/sim4')
import bpy, numpy as np
import mesh as Q
from base import *
o, arm = Q.load('Professions/Sports_Male_01')
print([s.material.name for s in o.material_slots], len(o.data.vertices), len(o.data.polygons))
from skel import *
me = o.data; me.calc_loop_triangles(); M4 = np.array(o.matrix_world)
V = (np.c_[np.array([v.co[:] for v in me.vertices]), np.ones(len(me.vertices))] @ M4.T)[:, :3] @ M.T
gi = {g.index: Q.target(g.name) for g in o.vertex_groups}; W = np.zeros((len(V), 22))
for i, v in enumerate(me.vertices):
    for g in v.groups:
        if g.group in gi: W[i, gi[g.group]] += g.weight
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
T = np.array([t.vertices[:] for t in me.loop_triangles]); mat = np.array([t.material_index for t in me.loop_triangles])
uv = np.zeros((len(V), 2)); uv[[l.vertex_index for l in me.loops]] = [x.uv[:] for x in me.uv_layers[0].data]
np.savez('/tmp/cloth/m021.npz', p=V, w=W, i=T, m=mat, u=uv)
print(V.min(0), V.max(0), len(T), np.bincount(mat))

"""an even net of triangles over the same surface; the open edges stay where they are"""
import numpy as np, pymeshlab
def even(p, i, edge=.006, rounds=12):
    ms = pymeshlab.MeshSet(); ms.add_mesh(pymeshlab.Mesh(p.astype(float), i.astype(int))); ms.meshing_merge_close_vertices(threshold=pymeshlab.PureValue(.0003)); ms.meshing_remove_duplicate_faces(); ms.meshing_remove_null_faces(); ms.meshing_repair_non_manifold_edges()
    ms.meshing_isotropic_explicit_remeshing(iterations=rounds, adaptive=False, targetlen=pymeshlab.PureValue(edge), featuredeg=75, checksurfdist=False)
    ms.meshing_remove_unreferenced_vertices(); m = ms.current_mesh(); return m.vertex_matrix().copy(), m.face_matrix().copy()
if __name__ == '__main__':
    d = np.load('/tmp/cloth/setup.npz'); q, I, kk = d['q'], d['I'], d['kk']
    for z in (1, 3):
        J = I[(kk[I] == 3).all(1)] if z == 3 else I[~(kk[I] == 3).any(1)]; u = np.unique(J); new = np.full(len(q), -1); new[u] = np.arange(len(u)); p, t = even(q[u], new[J])
        e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]); l = np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1) * 1000; s = np.sort(e, 1); E, c = np.unique(s, axis=0, return_counts=True); print(z, len(p), len(t), 'edges mm', np.percentile(l, [0, 1, 50, 99, 100]).round(2), 'open edges', (c == 1).sum(), 'more than two', (c > 2).sum())

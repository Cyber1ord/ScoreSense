"""the trained body in the shape of a footballer: broader above, slimmer at the waist. Everything stays on the same 22 joints"""
from base import *
def curve(y, pts):
    a = np.array(pts); return np.interp(y, a[:, 0], a[:, 1])
def smoothstep(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
WIDTH = [(.80, 1.), (.93, .985), (1.02, .93), (1.09, .905), (1.17, .935), (1.25, 1.0), (1.32, 1.045), (1.40, 1.045), (1.46, 1.02), (1.52, 1.)]
DEPTH = [(.80, 1.), (.93, .99), (1.03, .93), (1.10, .915), (1.18, .955), (1.26, 1.03), (1.33, 1.07), (1.40, 1.05), (1.46, 1.02), (1.52, 1.)]
def trained(p, W, B, arm=1.07, thigh=1.02):
    """p = places in the figure as it was made, W = how strongly each joint holds them"""
    p = p.copy(); y = p[:, 1]; q = p.copy(); q[:, 0] = p[:, 0] * curve(y, WIDTH); q[:, 2] = -.012 + (p[:, 2] + .012) * curve(y, DEPTH)
    # the arms keep their joints, only the flesh around the bone grows: most at shoulder and biceps, nothing at the wrist
    a = p.copy()
    for s, (c, e, h) in ((1, (7, 8, 9)), (-1, (11, 12, 13))):
        ax = B[e] - B[c]; L = np.linalg.norm(ax); ax = ax / L; t = np.clip(((p - B[c]) @ ax) / L, -.35, 1.); near = B[c] + ax * (((p - B[c]) @ ax)[:, None]); r = p - near; side = p[:, 0] * s > 0
        g = 1 + (arm - 1) * np.where(t < 1, 1 - .35 * smoothstep(.55, 1., t), .65); a[side] = (near + r * g[:, None])[side]
    wa = W[:, [7, 11]].sum(1) + W[:, [8, 12]].sum(1) * np.clip(1 - 0, 0, 1); wf = W[:, [8, 12]].sum(1); wh = W[:, [9, 13]].sum(1); wa = np.clip(wa - wf, 0, 1); body = W[:, [0, 1, 2, 3, 4, 6, 10]].sum(1)
    out = p + (q - p) * body[:, None] + (a - p) * wa[:, None]
    # forearm: the joint between them must not show
    for s, (e, h) in ((1, (8, 9)), (-1, (12, 13))):
        ax = B[h] - B[e]; L = np.linalg.norm(ax); ax = ax / L; t = np.clip(((p - B[e]) @ ax) / L, 0, 1); near = B[e] + ax * (((p - B[e]) @ ax)[:, None]); g = 1 + (arm - 1) * .65 * (1 - smoothstep(.15, .85, t)); out += np.where((p[:, 0] * s > 0)[:, None], (p - near) * ((g - 1) * wf)[:, None], 0)
    for s, (e, h) in ((1, (14, 15)), (-1, (18, 19))):
        ax = B[h] - B[e]; L = np.linalg.norm(ax); ax = ax / L; t = np.clip(((p - B[e]) @ ax) / L, 0, 1); near = B[e] + ax * (((p - B[e]) @ ax)[:, None]); g = 1 + (thigh - 1) * (1 - smoothstep(.4, .95, t)); w = W[:, [e]].sum(1); out += np.where((p[:, 0] * s > 0)[:, None], (p - near) * ((g - 1) * w)[:, None], 0)
    return out

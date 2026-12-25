"""what every step needs: the raw parts, the 22 joints, a pose from the menus, bending a mesh and bending it back"""
import json, struct, sys, numpy as np
sys.path.insert(0, '/home/claude/sports-prediction-app/manager/tools/figures')
MG = '/home/claude/sports-prediction-app/manager/'
R = '/tmp/gd/people/'
PAR = [-1,0,1,2,3,4,3,6,7,8,3,10,11,12,0,14,15,16,0,18,19,20]
BONES = ['Pelvis','Spine','Spine1','Spine2','Neck','Head','L Clavicle','L UpperArm','L Forearm','L Hand','R Clavicle','R UpperArm','R Forearm','R Hand','L Thigh','L Calf','L Foot','L Toe0','R Thigh','R Calf','R Foot','R Toe0']
def bind():
    b = open(MG + 'people/moves.bin', 'rb').read(); return np.array(json.loads(b[4:4 + struct.unpack('<I', b[:4])[0]])['bind'])
def q2m(q):                                                                          # x y z w
    x, y, z, w = np.moveaxis(q / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack([np.stack([1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], -1), np.stack([2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], -1), np.stack([2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)], -1)], -2)
def slerp(a, b, t):
    d = (a * b).sum(-1, keepdims=True); b = np.where(d < 0, -b, b); d = np.clip(np.abs(d), 0, 1); o = np.arccos(d); s = np.sin(o)
    return np.where(s < 1e-5, a * (1 - t) + b * t, (np.sin((1 - t) * o) * a + np.sin(t * o) * b) / np.maximum(s, 1e-9))
def clip(name):
    b = open(MG + 'data/idle.bin', 'rb').read(); n = struct.unpack('<I', b[:4])[0]; c = json.loads(b[4:4 + n])['clips'][name]; d = np.frombuffer(b[4 + n:], '<f2').astype(float)
    return d[c[0]:c[0] + c[1] * 91].reshape(c[1], 91)
def joints(h, q, B):
    """hips and 22 turns -> 22 matrices from the figure as it was made to where he stands"""
    m = q2m(q); G = np.zeros((22, 4, 4)); out = np.zeros((22, 4, 4))
    for k in range(22):
        L = np.eye(4); L[:3, :3] = m[k]; L[:3, 3] = h if PAR[k] < 0 else B[k] - B[PAR[k]]
        G[k] = L if PAR[k] < 0 else G[PAR[k]] @ L
        T = np.eye(4); T[:3, 3] = -B[k]; out[k] = G[k] @ T
    return out
def full(m, n=22):
    W = np.zeros((len(m['p']), n)); np.add.at(W, (np.arange(len(m['p']))[:, None], m['b'].astype(int)), m['w']); return W
def bend(p, W, J):
    A = np.einsum('ik,kab->iab', W, J[:, :3, :]); return np.einsum('iab,ib->ia', A[:, :, :3], p) + A[:, :, 3]
def unbend(p, W, J):
    A = np.einsum('ik,kab->iab', W, J[:, :3, :]); return np.linalg.solve(A[:, :, :3], (p - A[:, :, 3])[..., None])[..., 0]

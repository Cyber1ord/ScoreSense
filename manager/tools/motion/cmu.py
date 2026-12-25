import numpy as np, glob, os, sys, re
sys.path.insert(0, '/tmp/sim4')
from skel import *
from scipy.signal import butter, filtfilt
BP = np.load('/tmp/sim4/bind.npz')['pos']; IX = {b:i for i,b in enumerate(BONES)}
def eul(ch, deg):       # BVH channel order
    q = np.zeros((len(deg),4)); q[:,0] = 1
    for k, c in enumerate(ch):
        a = np.radians(deg[:,k])/2; r = np.zeros((len(deg),4)); r[:,0] = np.cos(a); r[:,1+'XYZ'.index(c[0])] = np.sin(a); q = qmul(q, r)
    return q
def bvh(f):
    L = open(f).read().split('\n'); names, off, par, ch = [], [], [], []; st = []; i = 0
    while 'MOTION' not in L[i]:
        w = L[i].split()
        if w and w[0] in ('ROOT','JOINT'):
            names.append(w[1]); par.append(st[-1] if st else -1); off.append(None); ch.append([]); cur = len(names)-1
        elif w and w[0] == 'End': cur = None
        elif w and w[0] == '{': st.append(cur if cur is not None else -9)
        elif w and w[0] == '}': st.pop()
        elif w and w[0] == 'OFFSET' and cur is not None: off[cur] = [float(x) for x in w[1:4]]
        elif w and w[0] == 'CHANNELS': ch[cur] = w[2:]
        i += 1
    n = int(L[i+1].split()[1]); dt = float(L[i+2].split()[2])
    D = np.array([[float(x) for x in l.split()] for l in L[i+3:i+3+n] if l.strip()])
    pos = {}; rot = {}; c = 0; off = np.array(off)
    for j, nm in enumerate(names):
        k = len(ch[j]); d = D[:, c:c+k]; c += k
        p = np.tile(off[j], (len(D),1))
        rc = [x for x in range(k) if 'rotation' in ch[j][x]]; pc = [x for x in range(k) if 'position' in ch[j][x]]
        if pc:
            p = np.zeros((len(D),3))
            for x in pc: p[:, 'XYZ'.index(ch[j][x][0])] = d[:, x]
        q = eul([ch[j][x] for x in rc], d[:, rc])
        if par[j] < 0: pos[nm], rot[nm] = p, q
        else:
            P = names[par[j]]; rot[nm] = qmul(rot[P], q); pos[nm] = pos[P] + qrot(rot[P], p)
    return names, pos, rot, dt
MAP = {'Pelvis':'Hips','Spine':'LowerBack','Spine1':'Spine','Spine2':'Spine1','Neck':'Neck1','Head':'Head','L Clavicle':'LeftShoulder','L UpperArm':'LeftArm','L Forearm':'LeftForeArm','L Hand':'LeftHand','R Clavicle':'RightShoulder','R UpperArm':'RightArm','R Forearm':'RightForeArm','R Hand':'RightHand','L Thigh':'LeftUpLeg','L Calf':'LeftLeg','L Foot':'LeftFoot','L Toe0':'LeftToeBase','R Thigh':'RightUpLeg','R Calf':'RightLeg','R Foot':'RightFoot','R Toe0':'RightToeBase'}
NEXT = {'L UpperArm':'L Forearm','L Forearm':'L Hand','R UpperArm':'R Forearm','R Forearm':'R Hand','L Thigh':'L Calf','L Calf':'L Foot','R Thigh':'R Calf','R Calf':'R Foot'}
def rest_turn(pos, rot):
    """turn of each joint from the man's rest pose to the recording's T pose"""
    A = {b: np.array([1.,0,0,0]) for b in BONES}
    for b, n in NEXT.items():
        mine = BP[IX[n]]-BP[IX[b]]; his = pos[MAP[n]][0]-pos[MAP[b]][0]
        A[b] = between(mine, his)
    for s in 'LR': A[s+' Hand'] = A[s+' Forearm']
    return A
def lowpass(x, fps, hz):
    b, a = butter(2, hz/(fps/2)); return filtfilt(b, a, x, axis=0, padlen=min(len(x)-1, 30))
def retarget(f, fps=30):
    names, pos, rot, dt = bvh(f); dt = dt*2 if re.search(r'/(141|143|75)_\d+\.bvh$', f) else dt; A = rest_turn(pos, rot); src = 1/dt
    leg = lambda P, a, b, c: np.linalg.norm(P[b]-P[a])+np.linalg.norm(P[c]-P[b])
    his = leg({k:pos[k][0] for k in pos}, 'LeftUpLeg','LeftLeg','LeftFoot'); mine = np.linalg.norm(BP[IX['L Calf']]-BP[IX['L Thigh']])+np.linalg.norm(BP[IX['L Foot']]-BP[IX['L Calf']])
    s = mine/his; Q = []
    for b in BONES: Q.append(qmul(qmul(rot[MAP[b]][1:], qinv(rot[MAP[b]][0])[None]), np.tile(A[b], (len(rot[MAP[b]])-1, 1))))
    Q = smooth_signs(np.stack(Q, 1)); P = pos['Hips'][1:]*s
    if len(P) < 40: return None
    Q = lowpass(Q, src, 9.0 if src > 40 else 7.0); Q /= np.linalg.norm(Q, axis=-1, keepdims=True); P = lowpass(P, src, 9.0)
    t = np.arange(0, (len(P)-1)*dt, 1/fps)/dt; i = np.floor(t).astype(int); u = (t-i)[:,None]; j = np.minimum(i+1, len(P)-1)
    P = P[i]*(1-u)+P[j]*u; Q = Q[i]*(1-u[...,None])+Q[j]*u[...,None]; Q /= np.linalg.norm(Q, axis=-1, keepdims=True)
    # hip joint of the recording sits a little differently: put the thighs where the man's thighs are
    return P, Q, src, s
def fk(P, Q):
    X = np.zeros((len(P), 22, 3)); X[:,0] = P
    for b in range(1, 22): X[:,b] = X[:,PAR[b]] + qrot(Q[:,PAR[b]], np.tile(BP[b]-BP[PAR[b]], (len(P),1)))
    return X
if __name__ == '__main__':
    out = {}
    for f in sorted(glob.glob('/tmp/look/cmu-mocap/data/*/*.bvh')):
        n = os.path.basename(f)[:-4]; r = retarget(f)
        if r is None: print(n, 'too short'); continue
        P, Q, src, s = r; X = fk(P, Q)
        # stand on the ground: the lowest toe over the clip touches y = the rest height of the toe joint
        toe = np.minimum(X[:,17,1], X[:,21,1]); g = np.percentile(toe, 5) - BP[17][1]; P = P.copy(); P[:,1] -= g
        v = np.linalg.norm(np.diff(lowpass(P[:,[0,2]], 30, 2.0) if len(P) > 40 else P[:,[0,2]], axis=0), axis=1)*30
        hips = Q[:,0]; fw = qrot(hips, np.tile([0,0,1.], (len(P),1))); yaw = np.unwrap(np.arctan2(fw[:,0], fw[:,2])); w = np.abs(np.gradient(lowpass(yaw, 30, 2.0) if len(P)>40 else yaw))*30*57.3
        out[n+'|p'] = P; out[n+'|q'] = Q
        print(f'{n:8} {len(P)/30:5.1f} s from {src:.0f}/s  speed mean {v.mean():4.2f} max {v.max():4.2f}  turning max {w.max():4.0f}/s  hip {P[:,1].min():.2f}-{P[:,1].max():.2f} scale {s:.4f}')
    np.savez_compressed('/tmp/sim4/cmu.npz', **out)

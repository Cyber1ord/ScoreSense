# made by hand, limbs given as directions on the pitch (x to his left, y up, z the way he faces): the overhead kick and the side volley.
#   python3 acro.py motion.bin        puts them at the end of the file (again and again: the old ones go out first)
import struct, sys
from base import *
from hand import piece, aim
from scipy.interpolate import PchipInterpolator
rot = lambda ax, deg: np.concatenate([[np.cos(np.radians(deg) / 2)], np.sin(np.radians(deg) / 2) * np.array(ax, float)])
inv = lambda q: q * np.array([1, -1, -1, -1.])
def pose(lean, roll, armL, armR, thL, caL, thR, caR, turn=0, curl=0, head=0, toeL=20, toeR=20):
    B = qmul(rot([0, 1, 0], turn), qmul(rot([0, 0, 1], -roll), rot([1, 0, 0], lean))); W = np.zeros((22, 4)); W[:] = B
    for b, k in ((1, .3), (2, .6), (3, 1.), (4, 1.), (5, 1.)): W[b] = qmul(B, rot([1, 0, 0], curl * k))
    W[5] = qmul(W[4], rot([1, 0, 0], head)); T = W[3]
    def to(b, d, frame): d = np.array(d, float); d /= np.linalg.norm(d); W[BONES.index(b)] = qmul(frame, aim(b, qrot(inv(frame)[None], d[None])[0], None))
    for b, d, f in (('L UpperArm', armL[0], T), ('L Forearm', armL[1], T), ('R UpperArm', armR[0], T), ('R Forearm', armR[1], T), ('L Thigh', thL, B), ('L Calf', caL, B), ('R Thigh', thR, B), ('R Calf', caR, B)): to(b, d, f)
    W[6] = W[10] = T; W[9] = W[8]; W[13] = W[12]; W[16] = qmul(W[15], rot([1, 0, 0], toeL)); W[20] = qmul(W[19], rot([1, 0, 0], toeR)); W[17] = W[16]; W[21] = W[20]; return W
def play(keys):
    n = int(round(keys[-1][0] * 30)) + 1; T = np.arange(n) / 30; kt = np.array([k[0] for k in keys]); PP = PchipInterpolator(kt, np.array([k[2] for k in keys], float))(T)
    KQ = smooth_signs(np.array([k[1] for k in keys])); QQ = PchipInterpolator(kt, KQ)(T); QQ /= np.linalg.norm(QQ, axis=-1, keepdims=True)
    X = fk(PP, QQ); fat = np.full(22, .07); fat[[0, 1, 2, 3]] = .13; fat[[16, 20]] = .05; fat[[17, 21]] = .012; fat[[9, 13, 8, 12]] = .035; low = (X[:, :, 1] - fat).min(1); PP[:, 1] += smooth(np.maximum(0, -low), 7).clip(0)
    return PP, smooth_signs(QQ)
def over():
    """his back to the goal: he jumps off his right foot, lies in the air, the legs change like scissors, and the right boot comes down on the ball above him"""
    return .46, play([
        (0.00, pose(12, 0, ([.45, -1, -.35], [.2, -.4, .9]), ([-.45, -1, -.35], [-.2, -.4, .9]), [.08, -1, .22], [0, -1, -.45], [-.08, -1, .35], [0, -1, -.55]), [0, .82, 0]),
        (0.14, pose(-6, 0, ([.7, -.6, .4], [.4, .3, .9]), ([-.7, -.6, .4], [-.4, .3, .9]), [.08, -.55, .85], [0, -1, -.30], [-.06, -1, .05], [0, -1, -.18]), [0, .86, -.05]),
        (0.28, pose(-42, 0, ([.95, -.2, .2], [.8, .3, .5]), ([-.95, -.2, .2], [-.8, .3, .5]), [.08, .55, .85], [0, -.10, 1], [-.06, -.80, .60], [0, -.75, -.55], curl=-6, head=20), [0, 1.10, -.16]),
        (0.46, pose(-88, 0, ([1, -.55, -.2], [.9, -.6, .1]), ([-1, -.55, -.2], [-.9, -.6, .1]), [.10, -.10, 1], [0, -.95, .45], [-.05, 1, -.02], [0, 1, -.16], curl=10, head=26, toeR=45), [0, 1.24, -.30]),
        (0.60, pose(-104, 0, ([.8, -.9, -.2], [.5, -1, -.1]), ([-.8, -.9, -.2], [-.5, -1, -.1]), [.12, .05, 1], [0, -.7, .7], [-.05, .80, -.65], [0, .55, -.85], curl=14, head=30, toeR=40), [0, .98, -.38]),
        (0.76, pose(-100, 0, ([.75, -.75, .25], [.4, -.9, .4]), ([-.75, -.75, .25], [-.4, -.9, .4]), [.14, .45, .85], [0, -.5, .85], [-.08, .85, .30], [0, .60, .55], curl=24, head=30), [0, .36, -.42]),
        (0.96, pose(-92, 0, ([.85, -.25, .3], [.7, -.35, .6]), ([-.85, -.25, .3], [-.7, -.35, .6]), [.16, .70, .70], [0, -.80, .60], [-.10, .75, .65], [0, -.60, .80], curl=18, head=24), [0, .17, -.45]),
        (1.30, pose(-62, 16, ([.7, -.8, -.2], [.4, -.9, -.2]), ([-.5, -.4, .75], [-.2, 0, 1]), [.35, .35, .85], [-.25, -.90, -.10], [-.10, .65, .75], [0, -.95, .15], curl=30, head=10), [.02, .19, -.40]),
        (1.68, pose(18, 10, ([.5, -.95, .1], [.2, -.95, .3]), ([-.35, -.7, .6], [-.1, -.3, 1]), [.12, -.55, .60], [0, -.45, -.88], [-.10, -.10, 1], [0, -1, -.15], curl=22, head=-6), [.02, .44, -.10]),
        (2.02, pose(16, 0, ([.35, -.95, -.1], [.12, -.7, .65]), ([-.35, -.95, .1], [-.12, -.5, .8]), [.09, -.92, .30], [0, -.80, -.60], [-.08, -.85, .55], [0, -1, -.25], curl=10, toeL=12, toeR=12), [0, .78, .10]),
        (2.25, pose(5, 0, ([.25, -1, -.05], [.10, -.85, .5]), ([-.25, -1, .05], [-.10, -.8, .55]), [.07, -1, .08], [0, -1, -.18], [-.07, -1, .16], [0, -1, -.14], curl=5, toeL=6, toeR=6), [0, .91, .22])])
def volley():
    """the ball comes down at the height of his hips: he falls away to his left and the right leg comes round flat"""
    return .36, play([
        (0.00, pose(8, 0, ([.45, -1, -.3], [.2, -.5, .8]), ([-.45, -1, .1], [-.2, -.4, .9]), [.08, -1, .15], [0, -1, -.25], [-.08, -1, .10], [0, -1, -.25]), [0, .88, 0]),
        (0.18, pose(-4, 14, ([.95, -.15, .35], [.7, .2, .7]), ([-.95, -.2, -.35], [-.7, .1, -.6]), [.02, -1, .16], [0, -1, -.14], [-.80, -.62, -.35], [-.45, -.45, -.85], turn=-30, toeR=40), [.04, .86, .08]),
        (0.36, pose(-10, 42, ([.90, .05, -.45], [.75, .2, -.6]), ([-.75, .75, -.1], [-.5, .9, .2]), [-.10, -1, .08], [0, -1, -.10], [-.62, -.12, .80], [-.50, -.04, .90], turn=6, toeR=48), [.14, .88, .14]),
        (0.50, pose(-6, 38, ([.75, -.3, -.7], [.5, -.2, -.85]), ([-.85, .5, .3], [-.6, .6, .55]), [-.10, -1, .04], [0, -1, -.16], [.10, -.10, 1], [.25, -.15, .95], turn=34, toeR=42), [.18, .87, .18]),
        (0.72, pose(8, 14, ([.6, -.8, -.4], [.3, -.6, .2]), ([-.65, -.6, .4], [-.3, -.1, .9]), [-.02, -1, -.10], [0, -1, -.35], [.08, -.72, .72], [.05, -1, -.12], turn=26), [.16, .84, .28]),
        (0.98, pose(6, 2, ([.35, -1, -.1], [.12, -.8, .55]), ([-.35, -1, .1], [-.12, -.7, .65]), [.06, -1, -.05], [0, -1, -.30], [-.06, -1, .28], [0, -1, -.18], turn=8, toeL=10, toeR=8), [.10, .90, .42])])
def clips():
    out = []
    for name, f in (('over', over), ('volley', volley)):
        hit, (P, Q) = f(); h = int(round(hit * 30)); p = piece(P, Q, 0, None, win=15, root=lambda y, x: (np.zeros(len(y)), x)); X = fk(P, Q); t = X[h, 21]
        up = float(t[1] + (.10 if name == 'over' else .04)); p.update(hit=h, ball=[float(t[0] - P[h, 0]), float(t[2] - P[h, 2] + (-.06 if name == 'over' else .14))]); out.append((name, 'acro', p, dict(s=up, v=0., T=0., dir=float(np.pi if name == 'over' else 0)))); print(name, 'hits at %.2f s, %.2f m high' % (hit, up), p['ball'], 'lowest', X[..., 1].min().round(2))
    return out
def add(path):
    d = open(path, 'rb').read(); _, n, nc = struct.unpack_from('<iii', d); p = 12 + 22 * 12; L = []
    for i in range(nc): L.append(d[p:p + 100]); p += 100
    Q = np.frombuffer(d, '<i2', n * 67, p).reshape(n, 67); p += n * 134; H = np.frombuffer(d, '<i2', n * 3, p).reshape(n, 3); p += n * 6; R = np.frombuffer(d, '<i2', n * 3, p).reshape(n, 3); p += n * 6; C = np.frombuffer(d, 'u1', n, p); assert p + n == len(d), (p + n, len(d))
    old = [c for c in L if c[32:40].rstrip(b'\0') == b'acro']
    if old: n = struct.unpack_from('<i', old[0], 40)[0]; L = L[:len(L) - len(old)]; Q, H, R, C = Q[:n], H[:n], R[:n], C[:n]
    a = n
    for name, k, p, x in clips():
        L.append(struct.pack('<32s8siii6d', name.encode(), k.encode(), a, p['n'], p['hit'], x['dir'], p['ball'][0], p['ball'][1], x['v'], x['T'], x['s'])); a += p['n']; q = np.asarray(p['q']); s = np.where(q[:, 1:, :1] < 0, -1, 1); q = np.concatenate([q[:, 0], (q[:, 1:] * s)[..., 1:].reshape(len(q), -1)], 1)
        Q = np.concatenate([Q, np.round(np.clip(q, -1, 1) * 32767).astype('<i2')]); H = np.concatenate([H, np.round(np.clip(p['hip'], -2.04, 2.04) * 16000).astype('<i2')]); R = np.concatenate([R, np.round(p['root'] * [3000, 3000, 1500]).clip(-32767, 32767).astype('<i2')]); C = np.concatenate([C, np.asarray(p['con']).astype('u1')])
    open(path, 'wb').write(struct.pack('<iii', 0x324d4d50, a, len(L)) + d[12:12 + 264] + b''.join(L) + Q.astype('<i2').tobytes() + H.astype('<i2').tobytes() + R.astype('<i2').tobytes() + C.tobytes()); print('clips', len(L), 'frames', a)
if __name__ == '__main__': add(sys.argv[1])

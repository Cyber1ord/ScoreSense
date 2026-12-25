# the keeper's saves and the jump of the wall, made by hand: the hips follow the laws of falling, feet stand on the grass until they push off,
# hands go to the ball by bending shoulder and elbow. Everything to his left; the match mirrors it.
from base import *
from scipy.interpolate import PchipInterpolator
G = 9.81
LONG = .705                                                                  # shoulder to the middle of a ball in the hands, arms nearly straight
def rot(ax, deg): return axq(ax, deg)
def aim(b, d):
    nx = {7: 8, 8: 9, 11: 12, 12: 13, 14: 15, 15: 16, 18: 19, 19: 20}[b]; return between(OFF[nx], np.asarray(d, float))
def curve(k):
    t = np.array([a[0] for a in k], float); v = np.array([a[1] for a in k], float); return PchipInterpolator(t, v, extrapolate=False), t[0], t[-1]
def at(c, t): f, a, b = c; return f(np.clip(t, a, b))
def vec(q, v): return qrot(q[None], np.asarray(v, float)[None])[0]
def unit(v): return v / max(1e-9, np.linalg.norm(v))
def ballistic(t0, p0, T, pT):
    """from p0 at t0 through pT at T: speed at the start"""
    d = T - t0; return np.array([(pT[0] - p0[0]) / d, (pT[1] - p0[1]) / d + G / 2 * d, (pT[2] - p0[2]) / d])
FAT = {0: .165, 1: .15, 2: .15, 3: .15, 5: .10, 7: .075, 11: .075, 14: .10, 18: .10, 15: .065, 19: .065}      # how thick he is round these joints
class Save:
    """one save. Keys are (second, value). ball = where he meets it at `hit`; ready = where the hands are before, seen from the hips"""
    def __init__(s, hit, end, hips, roll, turn, lean, bend, curl, ball, ready, ext, hold, spread, left, right, armup, headk=.8, elbow=(.9, -.25, -.55), paths=None):
        s.paths = paths                                                      # where the wrists go, on the pitch, when both hands do not hold the ball
        s.elbow = np.array(elbow, float)
        s.hit, s.end, s.ball, s.ready = hit, end, np.array(ball, float), np.array(ready, float)
        s.hips, s.roll, s.turn, s.lean, s.bend, s.curl, s.ext, s.hold, s.spread, s.armup = [curve(k) for k in (hips, roll, turn, lean, bend, curl, ext, hold, spread, armup)]; s.left, s.right, s.headk = left, right, headk
    def trunk(s, i, P, Q, lift):
        t = i / FPS; P[i] = at(s.hips, t); P[i, 1] += lift[i]; ro, tu, le, be, cu, up = (float(at(c, t)) for c in (s.roll, s.turn, s.lean, s.bend, s.curl, s.armup)); W = Q[i]
        B = qmul(rot([0, 0, 1], -ro), qmul(rot([0, 1, 0], tu), rot([1, 0, 0], le))); W[0] = B; c = B
        for b, k in ((1, .3), (2, .35), (3, .35)): c = qmul(c, qmul(rot([0, 0, 1], -be * k), rot([1, 0, 0], cu * k))); W[b] = c
        C = W[3]; W[6] = qmul(C, rot([0, 0, 1], 26 * up)); W[10] = qmul(C, rot([0, 0, 1], -26 * up)); W[4] = qmul(C, rot([1, 0, 0], 6)); W[5] = W[4]; W[7] = W[8] = W[9] = W[11] = W[12] = W[13] = C; return t, B, C, up
    def make(s):
        n = int(round(s.end * FPS)) + 1; lift = np.zeros(n)
        for turn_ in range(2):
            P = np.zeros((n, 3)); Q = np.zeros((n, 22, 4)); Q[..., 0] = 1
            for i in range(n): s.frame(i, P, Q, lift)
            if turn_ == 0:
                X = fk(P, Q); need = np.max([r - X[:, j, 1] for j, r in FAT.items()], 0).clip(0); w = np.array([.25, .5, .75, 1, .75, .5, .25]); pad = np.pad(need, 3, mode='edge'); lift = np.max([pad[k:k + n] * w[k] for k in range(7)], 0); lift = smooth(lift, 7).clip(0)
        return P, smooth_signs(Q)
    def frame(s, i, P, Q, lift):
        t, B, C, up = s.trunk(i, P, Q, lift); W = Q[i]
        # legs: on the grass or carried by the body
        for (a, b, f, toe), L, sg in ((LEG['L'], s.left, 1), (LEG['R'], s.right, -1)):
            hip = P[i] + vec(B, OFF[a]); w = float(at(L['down'], t)); air = hip + vec(B, at(L['air'], t)); g = at(L['spot'], t); yaw = float(at(L['yaw'], t)); heel = float(at(L['heel'], t))
            ft = qmul(yawq(np.radians(yaw)), rot([1, 0, 0], heel)); down = np.array([g[0], .004 + max(0., g[1]), g[2]]) - vec(ft, OFF[toe]); tgt = down * w + air * (1 - w); tgt[1] = max(tgt[1], .055)
            fw = vec(B, [sg * .22, 0, 1]) * (1 - w) + unit(vec(B, [0, 0, 1]) * .5 + vec(yawq(np.radians(yaw)), [0, 0, 1])) * w         # the knee goes to this side
            d = unit(tgt - hip); fw = unit(fw - d * (fw @ d)); W[a] = aim(a, d + fw * .4); W[b] = aim(b, d - fw * .4); reach(P, Q, i, a, b, f, tgt)
            cf = qmul(W[b], rot([1, 0, 0], float(at(L['point'], t)))); W[f] = slerp(cf[None], ft[None], w)[0]; W[toe] = W[f]
            low_ = tgt[1] + vec(W[f], OFF[toe])[1]
            if low_ < .0: tgt = tgt + [0, -low_, 0]; keep = W[f].copy(); reach(P, Q, i, a, b, f, tgt); W[f] = W[toe] = keep
        # arms to the ball
        X = fk(P[i:i+1], Q[i:i+1])[0]; mid = (X[7] + X[11]) / 2; e = float(at(s.ext, t)); sp = at(s.spread, t); first = P[i] + vec(yawq(np.radians(float(at(s.turn, t)) * .5)), s.ready); d = unit(s.ball - mid)
        if t <= s.hit + 1e-6: s.way = vec(C * [1, -1, -1, -1], d); s.far = min(LONG + .02, np.linalg.norm(s.ball - mid)); far = s.far if t > s.hit - .02 else min(LONG, np.linalg.norm(s.ball - mid)); H = first * (1 - e) + (mid + d * far) * e; dr = d
        else:
            hold = at(s.hold, t); k = hold[0]; dr = unit(vec(C, unit(s.way * (1 - k) + unit(np.array([hold[1], hold[2], hold[3]])) * k))); H = mid + dr * (s.far + (hold[4] - s.far) * k); H[1] = max(H[1], .115); H = first * (1 - e) + H * e; dr = unit(H - mid)
        s.H = H; low = np.clip((.55 - mid[1]) / .3, 0, 1)
        ahead = vec(C, [0, .15, 1]); dr = unit(ahead * (1 - e) + dr * e)
        for (a, b, h), sg in ((ARM['L'], 1), (ARM['R'], -1)):
            if s.paths:
                tgt = np.array(at(s.paths['L' if sg > 0 else 'R'], t)); tgt[1] = max(tgt[1], .05); d = unit(tgt - X[a]); out = unit(vec(C, [sg * .5, -.3, -.9]) + np.array([sg * .3, .2, 0])); out = unit(out - d * (out @ d)); W[a] = aim(a, d + out * .45); W[b] = aim(b, d - out * .45); reach(P, Q, i, a, b, h, tgt); flat = np.clip((.16 - tgt[1]) / .08, 0, 1); W[h] = qmul(W[b], rot([1, 0, 0], -50 * float(flat))); continue
            side = vec(C, [1, 0, 0]); side = unit(side - dr * (side @ dr)); over = np.cross(dr, side); tgt = H - dr * sp[2] * e + side * sg * sp[0] + over * sg * sp[1]; tgt[1] = max(tgt[1], .045); d = unit(tgt - X[a]); g_ = np.array([.35, -.6, -.8]) * (1 - e) + s.elbow * e; out = vec(C, [sg * g_[0], g_[1], g_[2]]) + np.array([0, 1.6, 0]) * low * (sg > 0) + np.array([0, .5, 0]) * low; out = unit(out - d * (out @ d))
            W[a] = aim(a, d + out * .45); W[b] = aim(b, d - out * .45); reach(P, Q, i, a, b, h, tgt); back = float(np.clip(up, 0, 1)) * 24; W[h] = qmul(W[b], rot([1, 0, 0], -back))
        # eyes on the ball, as far as the neck allows
        look = unit((s.ball if t < s.hit else H) - X[5]); f = vec(C, [0, 0, 1]); g = between(f, look); an = 2 * np.arccos(min(1, abs(g[0]))); k = min(1, np.radians(58) / max(an, 1e-6)) * s.headk; g = slerp(np.array([[1., 0, 0, 0]]), g[None], k)[0]; W[5] = qmul(g, C); W[4] = slerp(C[None], W[5][None], .45)[0]
def foot(spot, down, air, yaw=None, heel=None, point=None):
    c = lambda k, d: curve(k if k else [(0, d), (1, d)]); return dict(spot=curve(spot), down=curve(down), air=curve(air), yaw=c(yaw, 0), heel=c(heel, 0), point=c(point, 30))
def fly(t0, p0, T, pT, land, to_, end, slide):
    """keys of the hips from t0: falling through pT at T until `land`, then sliding on by `slide` metres"""
    v = ballistic(t0, p0, T, pT); K = []
    for t in np.arange(t0, land + 1e-6, 1 / 30): d = t - t0; K.append((t, [p0[0] + v[0] * d, max(to_, p0[1] + v[1] * d - G / 2 * d * d), p0[2] + v[2] * d]))
    x, y, z = K[-1][1]; K.append((land + .12, [x + slide * .55, to_, z + .02])); K.append((land + .32, [x + slide * .95, to_, z + .03])); K.append((end, [x + slide, to_, z + .03])); return K

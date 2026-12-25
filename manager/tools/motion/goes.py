# walking, jogging, starting, stopping, turning, guarding: the recordings at their true speed
from base import *
GO = '''07_01 07_03 07_06 07_08 07_10 07_11 08_01 08_03 08_06 08_08 08_09 16_15 16_31 16_47 35_01 69_01 104_19 143_32 141_25
16_11 16_13 16_23 16_25 16_17 16_18 16_19 16_27 16_29 69_20 69_24 69_28 69_31 69_06:0:18 69_12:0:16 91_03 91_04
16_33 16_34 141_30 143_29:0:12 143_38:0:10
69_34:0:12 69_36:0:12 69_39:0:12 69_51 69_54 143_39 141_31
69_42:0:14 69_46:0:14 69_50:0:14 69_56:0:12 69_60 69_66 143_40 141_33 143_39*1.8 141_31*1.9 69_54*2 69_34:0:6*2 143_40*1.9 141_33*1.9
69_13:0:14 69_16:0:10 69_18:0:10
16_35 16_36 16_37 16_38 16_39 16_40 16_55 16_56 35_17 35_19 35_21 35_24 104_04 104_37
139_10 139_12 139_13 143_04 143_42 141_34
16_41 16_42 16_43 16_44 16_51 16_52 16_53 16_54 127_09 127_10 127_11 127_12 127_13 127_14 127_15 127_16
16_45 16_46 16_48 16_49 16_50 09_01 09_06 128_02 128_03 127_06 127_07
16_08 16_57 104_08 104_09 104_10 104_53 104_54 104_55 104_56 104_57 127_03 127_04 127_17 127_18 127_19 127_20 128_05 128_06 128_07 143_01 143_02 143_03 141_01 141_02 141_03
102_11 102_13 102_14 78_18 78_19 78_20 78_21 78_24 78_25 78_26 78_27 78_28 78_29 78_30
m_walk_start m_walk_stop m_walk_neutral_01 m_walk_neutral_03 m_walk_stroll_01 m_walk_fast_01 m_run_slow_01 m_run_start m_run_stop m_walk_to_run m_run_to_walk
m_turn_left_60 m_turn_left_90 m_turn_left_120 m_turn_left_180 m_turn_left_60_to_walk m_turn_left_120_to_walk m_turn_left_180_to_walk m_turn_right_90 m_turn_right_180'''.split()
def tidy(P, Q, n):
    """the figures of the second collection hold their arms far out and their hands flat"""
    if n[:2] == 'm_' and not any(k in n for k in ('cheer', 'clap', 'wave', 'stretch', 'angry', 'talk')):
        deg = 7.5 if 'idle' in n or 'turn' in n else 5.0
        for sd, b0 in (('L', 7), ('R', 11)):
            a = np.radians(deg) / 2 * (-1 if sd == 'L' else 1); f = qrot(Q[:, 3], np.tile([0, 0, 1.], (len(Q), 1))); r = np.concatenate([np.full((len(Q), 1), np.cos(a)), f * np.sin(a)], 1)
            for b in (b0, b0 + 1, b0 + 2): Q[:, b] = qmul(r, Q[:, b])
            fo = Q[:, b0 + 1]; h = Q[:, b0 + 2] * np.sign(np.sum(Q[:, b0 + 2] * fo, -1, keepdims=True)); h = h * .35 + fo * .65; Q[:, b0 + 2] = h / np.linalg.norm(h, axis=-1, keepdims=True)
    return P, Q
def face(Q, want=-4., k=1.):
    """the bias of a recording is taken away: the middle of all pictures looks straight ahead, movements of the head stay"""
    f = qrot(Q[:, 5], np.tile([0, 0, 1.], (len(Q), 1))); p = np.degrees(np.arcsin(np.clip(f[:, 1], -1, 1))); d = np.clip(want - np.median(p), -35, 35) * k; ax = qrot(Q[:, 5], np.tile([1., 0, 0], (len(Q), 1))); r = np.concatenate([np.full((len(Q), 1), np.cos(np.radians(-d) / 2)), ax * np.sin(np.radians(-d) / 2)], 1); h = np.concatenate([np.full((len(Q), 1), np.cos(np.radians(-d) / 4)), ax * np.sin(np.radians(-d) / 4)], 1)
    Q = Q.copy(); Q[:, 5] = qmul(r, Q[:, 5]); Q[:, 4] = qmul(h, Q[:, 4]); return Q
def quick(P, Q, k):
    t = np.arange(0, len(P) - 1, k); i = t.astype(int); u = t - i; return P[i] * (1 - u[:, None]) + P[i + 1] * u[:, None], slerp(Q[i], Q[i + 1], u[:, None, None])
def go(n):
    n, _, fast = n.partition('*'); n, *lim = n.split(':'); P, Q = tidy(*get(n), n); Q = face(Q); fast = float(fast or 1); P, Q = (P, Q) if fast == 1 else quick(P, Q, fast); p = piece(P, Q, *([float(x) for x in lim] or [0])); X = fk(p['hip'], world(p['q'])); hy = np.maximum(X[:, 9, 1], X[:, 13, 1]); bad = hy > 1.32
    for k in range(1, 7): bad[:-k] |= (hy > 1.32)[k:]
    # the first and last tenth of a second of a recording is often a jump of the cameras
    low = n[:3] == '78_' and int(n[3:]) >= 18; p['con'] = p['con'] | bad * 4 | (8 if low else 0); return p
if __name__ == '__main__':
    tot = 0; sp = []; bad = 0
    for n in GO:
        p = go(n); v = np.hypot(p['root'][:, 0], p['root'][:, 1]); tot += p['n']; sp.append(v); X = fk(p['hip'], world(p['q'])); r = p['root']
        # how far the standing foot slides
        s = []
        for t, b in ((17, 1), (21, 2)):
            V = np.gradient(X[:, t], axis=0) * 30; wx = V[:, 0] + r[:, 0] + r[:, 2] * X[:, t, 2]; wz = V[:, 2] + r[:, 1] - r[:, 2] * X[:, t, 0]; c = (p['con'] & b) > 0; s += list(np.hypot(wx, wz)[c])
        print(f"{n:22s}{p['n']/30:5.1f}s v {v.mean():.1f} max {np.percentile(v,97):.1f} back {np.mean(r[:,1]<-.4):.2f} side {np.mean(abs(r[:,0])>.7):.2f} turn {np.percentile(abs(r[:,2]),90):.1f} hands up {np.mean((p['con']&4)>0):.2f} foot slides {np.mean(s) if s else 0:.2f} head {np.degrees(np.arcsin(np.clip(qrot(world(p['q'])[:,5],np.tile([0,0,1.],(p['n'],1)))[:,1],-1,1))).std():.0f}")
    sp = np.concatenate(sp); print('frames', tot, 'seconds', tot / 30, np.round(np.histogram(sp, bins=np.arange(0, 6.5, .5))[0] / 30))

# all movements of the game in one file: runs as double steps, walks and turns, kicks, headers, falls, cheers, the keeper
import struct
from jumps import *
from goes import GO, go, tidy, face
import hand
from saves import SAVES, held
OUT = '/home/claude/sports-prediction-app/manager/data/motion.bin'
IDLE = [('m_idle_breathe_01', 0, None), ('m_idle_neutral_01', 0, 9), ('m_idle_look_around_01', 0, None), ('m_idle_neutral_03', 0, 8), ('m_idle_neutral_05', 0, 8), ('m_idle_waiting_01', 0, 9), ('m_idle_breathe_02', 0, 6), ('m_idle_look_around_03', 0, 6)]
MOOD = (('m_cheer_03', 0, None), ('m_cheer_04', 0, None), ('m_cheer_05', 0, None), ('m_cheer_02', 4, 10), ('m_claphands_01', 0, 4), ('m_idle_angry_01', 2, 7), ('m_gestic_talk_angry_01', 2, 7), ('m_idle_neutral_02', 0, 8), ('m_idle_stretch_arms_01', 0, None), ('m_wave_01', 0, None))
def build():
    out = []; add = lambda n, k, p, **x: out.append((n, k, dict(p, **x)))
    for i, S in enumerate(STY):
        for j, c in enumerate(S):
            ph = np.arange(N) / N; con = (((ph - DOWN) % 1) <= OFF_ - DOWN) * 1 + (((ph + .5 - DOWN) % 1) <= OFF_ - DOWN) * 2
            add(f'run_{i}_{j}', 'run', dict(hip=c['h'], q=c['q'], root=np.tile([0, c['v'], 0], (N, 1)), con=con, n=N), v=c['v'], T=c['T'], s=c['s'])
    for n in GO: add(n.replace(':', '_').replace('*', 'x'), 'go', go(n))
    for n, a, z in IDLE:
        P, Q = tidy(*get(n), n); z = min(z or 1e9, len(P) / 30); add(n, 'go', piece(P, Q, a, z))
    k = 0
    for v in (2.9, 3.8, 4.8, 5.8, 6.9):
        for d in (-14, 12, 38):
            for kind in ('pass', 'drive'):
                src = (('10_03', '10_05', '10_01') if kind == 'pass' else ('11_01', '10_06', '11_01'))[k % 3]; o = kick((0, 1, 4, 2, 3)[k % 5], v, d, kind, src); p = cut(o); k += 1; p['con'] = np.asarray(p['con']); add(f'{kind}_{v:.1f}_{d:+d}', 'kick', p, T=float(kind == 'drive'), s=0.)
    for n in ('10_01', '10_02', '10_03', '10_05', '10_06', '11_01'):
        p = hand.kick0(n); add('kick_' + n, 'kick', p, v=float(np.hypot(*p['root'][max(0, p['hit'] - 8):p['hit'], :2].T).mean()), T=2., s=0.)
    for n, p in (('header', header('143_06', 21, 22)), ('header_run', header('127_26', 19, 24)), ('header_leap', header('49_05', 19, 20)), ('header_far', header('127_21', 20, 24)), ('header_low', nod())): add(n, 'head', p, T=0., s=p['up'])
    for n, a, z in (('127_23', .35, 2.6), ('127_24', .35, 2.5), ('128_10', .5, 3.0)): add('fall_' + n, 'fall', piece(*get(n), a, z))
    for n in ('dive_near', 'dive_low', 'dive_low_far', 'dive_mid', 'dive_mid_far', 'dive_high', 'dive_high_far', 'catch', 'catch_high', 'scoop', 'tip', 'hop'):
        w = SAVES[n](); P, Q = w.make(); p = piece(P, Q, 0, None, win=31, root=lambda y, x: (np.zeros(len(y)), x)); h = int(round(w.hit * FPS)); b = held(P, Q, h); kind = 'hop' if n == 'hop' else 'dive'
        add(n, kind, p, hit=h, ball=[b[0] - P[h, 0], b[2] - P[h, 2]], s=b[1], dir=0., v=b[0], T=float(n in ('catch', 'catch_high', 'scoop', 'tip', 'hop')))
    for n in ('rise', 'rise_ball'):
        P, Q = SAVES[n]().make(); add(n, 'rise', piece(P, Q, 0, None, win=31, root=lambda y, x: (np.zeros(len(y)), x)))
    P, Q = hand.slide(); p = piece(P, Q, 0, None, win=15, root=lambda y, x: (np.zeros(len(y)), x)); X = fk(P, Q); h = 10; add('slide', 'slide', p, hit=h, ball=[float(X[h, 21, 0] - P[h, 0]), float(X[h, 21, 2] - P[h, 2] + .14)], dir=0.)
    for n, a, z in MOOD:
        P, Q = tidy(*get(n), n); add(n, 'mood', piece(P, Q, a, min(z or 1e9, len(P) / 30)))
    return out
def write(B, path=OUT):
    b = struct.pack('<iii', 0x324d4d50, sum(p['n'] for _, _, p in B), len(B)) + np.asarray(BP, '<f4').tobytes(); a = 0; H, Q, R, C = [], [], [], []
    for n, k, p in B:
        bx, bz = p.get('ball', (0., 0.)) or (0., 0.); b += struct.pack('<32s8siii6d', n.encode()[:31], k.encode(), a, p['n'], -1 if p.get('hit') is None else p['hit'], p.get('dir') or 0., bx, bz, p.get('v', 0.), p.get('T', 0.), p.get('s', 0.)); a += p['n']; H.append(p['hip']); Q.append(p['q']); R.append(p['root']); C.append(p['con'])
    H, Q, R, C = map(np.concatenate, (H, Q, R, C)); s = np.where(Q[:, 1:, :1] < 0, -1, 1); q = np.concatenate([Q[:, 0], (Q[:, 1:] * s)[..., 1:].reshape(len(Q), -1)], 1)
    b += np.round(np.clip(q, -1, 1) * 32767).astype('<i2').tobytes() + np.round(np.clip(H, -2.04, 2.04) * 16000).astype('<i2').tobytes() + np.round(R * [3000, 3000, 1500]).clip(-32767, 32767).astype('<i2').tobytes() + C.astype('u1').tobytes(); open(path, 'wb').write(b); print('frames', a, '%.0f s' % (a / 30), 'clips', len(B), '%.2f MB' % (len(b) / 1e6))
if __name__ == '__main__':
    B = build(); np.save('built.npy', np.array(B, object), allow_pickle=True); write(B, sys.argv[1] if len(sys.argv) > 1 else OUT); import collections; c = collections.Counter(); [c.update({k: p['n']}) for _, k, p in B]; print(dict(c))

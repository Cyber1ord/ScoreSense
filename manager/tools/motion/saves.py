# the saves themselves: low, middle and high dives at two distances each, a fall to the near side, a catch, a scoop, a tip over the bar, the jump of the wall
from dives import *
HIP = [0, .80, 0]; HANDS = [0, .05, .33]                                      # ready for the shot: knees bent, hands in front of the hips, seen from the hips
def dive(D, Y, T, roll, off=.60, ypush=.72, push=None, step=.13, land_roll=94, slide=.28, body=1.36, low=0., end=1.35):
    """D metres to his left, ball Y high, met T seconds after the start. roll = how far he lies over when he meets it"""
    a = np.radians(roll); pT = np.array([D - body * np.sin(a), Y - body * np.cos(a), .14]); t0 = push or T - .26; p0 = np.array([off * pT[0], ypush, .07]); v = ballistic(t0, p0, T, pT)
    vy = v[1] - G * (T - t0); tl = (vy + np.sqrt(max(0, vy * vy + 2 * G * max(0, pT[1] - .19)))) / G; land = T + max(.03, tl); end = max(end, land + .42)
    hips = [(0, HIP), (t0 * .32, [p0[0] * .10, .755, .02]), (t0 * .68, [p0[0] * .46, min(.74, ypush + .02) - low * .05, .05])] + fly(t0, p0, T, pT, land, .185, end, slide); hips = sorted({round(k[0], 4): k for k in hips}.values(), key=lambda k: k[0])
    r = [(0, 0), (t0 * .35, 7), (t0 * .7, 20), (t0, .5 * roll + 4), (T, roll), (land, max(roll + 4, land_roll - 4)), (land + .12, land_roll), (end, land_roll - 2)]
    tu = [(0, 0), (t0 * .6, 14), (T, 8), (land, 18), (land + .2, 32), (end, 34)]
    le = [(0, 20), (t0 * .5, 22), (t0, 10), (T, 2), (land, 4), (end, 8)]
    be = [(0, 0), (t0 * .5, 14), (t0, 16), (T, 6), (land, -8), (land + .15, -5), (end, -4)]
    cu = [(0, 14), (t0, 6), (T, -8), (land, 4), (end, 12)]
    ext = [(0, 0), (t0 * .35, .06), (t0, .62), (T - .07, .95), (T, 1), (end, 1)]
    hold = [(T, [0, 0, 1, .2, .66]), (land, [.25, 0, 1, .3, .66]), (land + .22, [1, .10, .80, .62, .54]), (end, [1, .10, .70, .74, .50])]
    spread = [(0, [.35, 0, 0]), (t0 * .5, [.28, 0, .04]), (t0, [.14, .02, .12]), (T, [.04, .085, .14]), (land, [.03, .09, .13]), (end, [.05, .08, .11])]
    left = foot([(0, [.17, 0, .04]), (.05, [.17, 0, .04]), (t0 * .28, [.17 + step * .5, .05, .06]), (t0 * .45, [.17 + step, 0, .08]), (end, [.17 + step, 0, .08])], [(0, 1), (t0 - .02, 1), (t0 + .10, 0), (end, 0)],
                [(0, [.02, -.78, 0]), (t0, [-.02, -.78, -.10]), (T, [.0, -.77, -.18]), (land, [.02, -.74, -.10]), (land + .2, [.02, -.66, .06]), (end, [.02, -.62, .14])], yaw=[(0, 22), (t0 * .45, 48), (1, 48)], heel=[(0, 2), (t0 * .6, 4), (t0, 38), (t0 + .1, 50), (end, 50)], point=[(0, 20), (T, 46), (land, 40), (end, 30)])
    right = foot([(0, [-.17, 0, .02]), (1, [-.17, 0, .02])], [(0, 1), (t0 * .74, 1), (t0 * .74 + .12, 0), (end, 0)],
                [(0, [-.02, -.78, 0]), (t0 * .8, [-.02, -.70, -.12]), (t0 + .06, [-.03, -.52, .02]), (T, [-.06, -.48, .04]), (land, [.02, -.56, .10]), (land + .2, [.04, -.56, .22]), (end, [.06, -.56, .26])], yaw=[(0, -18), (1, -10)], heel=[(0, 2), (t0 * .5, 14), (t0 * .74, 44), (end, 50)], point=[(0, 20), (T, 40), (land, 30), (end, 22)])
    up = [(0, 0), (t0 * .5, .15), (T - .06, .95), (T, 1), (land, .9), (end, .7)]
    return Save(T, end, hips, r, tu, le, be, cu, [D, Y, .30], HANDS, ext, hold, spread, left, right, up)
SAVES = {
    'dive_mid_far': lambda: dive(2.65, 1.05, .66, 78),
    'dive_mid': lambda: dive(1.75, 1.10, .52, 66, step=.10),
    'dive_low_far': lambda: dive(2.45, .24, .62, 95, ypush=.62, low=1, off=.52, slide=.4),
    'dive_low': lambda: dive(1.55, .22, .48, 90, ypush=.60, low=1, off=.55, step=.08, slide=.22),
    'dive_high_far': lambda: dive(2.35, 2.00, .70, 52, ypush=.80, off=.52, push=.44, slide=.35),
    'dive_high': lambda: dive(1.45, 2.05, .56, 38, ypush=.80, off=.52, push=.32, step=.10, slide=.2),
}
def stand(T, end, hips, ball, lean, curl, hold, spread, ready=HANDS, ext=None, up=None, left=None, right=None, roll=None, turn=None, bend=None, headk=.8):
    """he stays on his feet: a catch, a scoop, a jump"""
    z = [(0, 0), (end, 0)]; L = left or foot([(0, [.17, 0, .04]), (end, [.17, 0, .04])], [(0, 1), (end, 1)], [(0, [.02, -.78, 0]), (end, [.02, -.78, 0])], yaw=[(0, 20), (end, 20)]); R = right or foot([(0, [-.17, 0, .02]), (end, [-.17, 0, .02])], [(0, 1), (end, 1)], [(0, [-.02, -.78, 0]), (end, [-.02, -.78, 0])], yaw=[(0, -18), (end, -18)])
    return Save(T, end, hips, roll or z, turn or z, lean, bend or z, curl, ball, ready, ext or [(0, 0), (T * .35, .12), (T - .05, .96), (T, 1), (end, 1)], hold, spread, L, R, up or z, headk, elbow=(.55, -1, -.2))
def catch():
    e = 1.0; return stand(.30, e, [(0, HIP), (.18, [0, .79, .02]), (.34, [0, .80, .0]), (.7, [0, .84, 0]), (e, [0, .87, 0])], [0, 1.22, .50], [(0, 20), (.2, 14), (.34, 10), (e, 4)], [(0, 14), (.3, 8), (.42, 22), (e, 12)],
        [(.30, [0, 0, -.1, 1, .50]), (.46, [1, .02, -.45, .75, .34]), (e, [1, .02, -.45, .75, .33])], [(0, [.35, 0, 0]), (.3, [.085, 0, .13]), (.46, [.13, 0, .06]), (e, [.13, 0, .06])])
def catch_high():
    e = 1.15; t0, land = .30, .30 + .36; h = lambda t: .80 + 1.75 * (t - t0) - G / 2 * (t - t0) ** 2
    hips = [(0, HIP), (.14, [0, .74, .02]), (t0, [0, .80, .06])] + [(t, [0, h(t), .06 + .3 * (t - t0)]) for t in np.arange(t0 + 1 / 30, land, 1 / 30)] + [(land, [0, .80, .17]), (land + .12, [0, .73, .19]), (e, [0, .85, .20])]
    f = lambda sg: foot([(0, [.15 * sg, 0, .02]), (t0, [.15 * sg, 0, .02]), (land, [.17 * sg, 0, .20]), (e, [.17 * sg, 0, .20])], [(0, 1), (t0, 1), (t0 + .06, 0), (land - .08, 0), (land, 1), (e, 1)], [(0, [0, -.78, 0]), (.44, [0, -.74 if sg > 0 else -.60, -.05 if sg > 0 else .12]), (e, [0, -.78, 0])], yaw=[(0, 16 * sg), (e, 16 * sg)], heel=[(0, 2), (.16, 6), (t0, 48), (t0 + .1, 55), (land - .05, 40), (land + .06, 4), (e, 2)], point=[(0, 20), (.45, 50), (land, 30), (e, 10)])
    return stand(.46, e, hips, [0, 2.12, .42], [(0, 20), (.3, 6), (.46, 0), (land, 8), (e, 5)], [(0, 14), (.3, 0), (.46, -6), (land, 14), (e, 12)], [(.46, [0, 0, .5, 1, .66]), (.62, [.5, 0, .25, .9, .5]), (.86, [1, .02, -.45, .75, .34]), (e, [1, .02, -.45, .75, .33])],
        [(0, [.35, 0, 0]), (.46, [.075, .0, .12]), (.8, [.13, 0, .06]), (e, [.13, 0, .06])], up=[(0, 0), (.2, .1), (.44, 1), (.6, .8), (.86, 0), (e, 0)], left=f(1), right=f(-1))
def scoop():
    e = 1.35; L = foot([(0, [.17, 0, .04]), (.06, [.17, 0, .04]), (.18, [.16, .05, .18]), (.30, [.15, 0, .30]), (e, [.15, 0, .30])], [(0, 1), (e, 1)], [(0, [0, -.78, 0]), (e, [0, -.78, 0])], yaw=[(0, 20), (.3, 12), (e, 12)], heel=[(0, 2), (.3, 0), (e, 0)]); R = foot([(0, [-.17, 0, .02]), (.1, [-.17, 0, .02]), (.32, [-.18, 0, -.12]), (.8, [-.18, 0, -.10]), (e, [-.17, 0, .16])], [(0, 1), (e, 1)], [(0, [0, -.78, 0]), (e, [0, -.78, 0])], yaw=[(0, -18), (.32, -30), (e, -16)], heel=[(0, 2), (.14, 20), (.34, 62), (.75, 60), (1.05, 14), (e, 2)])
    return stand(.38, e, [(0, HIP), (.16, [0, .70, .05]), (.38, [-.01, .46, .10]), (.55, [-.01, .45, .10]), (.95, [0, .74, .12]), (e, [0, .87, .14])], [.02, .16, .52], [(0, 20), (.2, 36), (.38, 48), (.55, 44), (.95, 20), (e, 5)], [(0, 14), (.38, 42), (.6, 46), (1., 20), (e, 12)],
        [(.38, [0, 0, 0, 1, .6]), (.62, [1, .02, -.62, .60, .36]), (e, [1, .02, -.45, .75, .33])], [(0, [.35, 0, 0]), (.38, [.09, 0, .08]), (.62, [.13, 0, .06]), (e, [.13, 0, .06])], left=L, right=R)
def tip():
    e = 1.25; t0 = .32; v = 2.55; land = t0 + 2 * v / G + .02; h = lambda t: .82 + v * (t - t0) - G / 2 * (t - t0) ** 2; T = .52
    hips = [(0, HIP), (.15, [.02, .70, .02]), (t0, [.06, .82, -.02])] + [(t, [.06 + .35 * (t - t0), h(t), -.02 - .45 * (t - t0)]) for t in np.arange(t0 + 1 / 30, land, 1 / 30)] + [(land, [.25, .80, -.26]), (land + .14, [.26, .70, -.30]), (e, [.26, .84, -.30])]
    f = lambda sg: foot([(0, [.15 * sg, 0, .02]), (t0, [.15 * sg, 0, .02]), (land, [.25 + .18 * sg, 0, -.24]), (e, [.25 + .18 * sg, 0, -.26])], [(0, 1), (t0, 1), (t0 + .06, 0), (land - .08, 0), (land, 1), (e, 1)], [(0, [0, -.78, 0]), (T, [0, -.76 if sg > 0 else -.58, -.10 if sg > 0 else .10]), (e, [0, -.78, 0])], yaw=[(0, 16 * sg), (e, 16 * sg)], heel=[(0, 2), (.16, 6), (t0, 48), (t0 + .1, 55), (land - .05, 40), (land + .06, 4), (e, 2)], point=[(0, 20), (.5, 52), (land, 30), (e, 10)])
    return stand(T, e, hips, [.18, 2.40, .16], [(0, 20), (t0, 2), (T, -10), (land, 6), (e, 6)], [(0, 14), (t0, -4), (T, -16), (land, 10), (e, 10)], [(T, [0, 0, 1, 0, .66]), (.7, [.4, 0, 1, .2, .62]), (land + .1, [1, .1, -.2, 1, .45]), (e, [1, 0, -.55, .8, .45])],
        [(0, [.35, 0, 0]), (T, [.05, 0, .10]), (.8, [.18, 0, .04]), (e, [.35, 0, 0])], up=[(0, 0), (.2, .1), (T - .03, 1), (.75, .8), (land + .1, .1), (e, 0)], left=f(1), right=f(-1), bend=[(0, 0), (T, 7), (land, 0), (e, 0)])
def hop():
    """the wall: everybody jumps as the ball is hit, hands in front of the body"""
    e = 1.05; t0 = .22; v = 2.6; land = t0 + 2 * v / G; T = t0 + v / G; h = lambda t: .88 + v * (t - t0) - G / 2 * (t - t0) ** 2
    hips = [(0, [0, .87, 0]), (.12, [0, .74, .03]), (t0, [0, .88, 0])] + [(t, [0, h(t), 0]) for t in np.arange(t0 + 1 / 30, land, 1 / 30)] + [(land, [0, .87, 0]), (land + .11, [0, .77, .03]), (e, [0, .87, 0])]
    f = lambda sg: foot([(0, [.13 * sg, 0, .02]), (e, [.13 * sg, 0, .02])], [(0, 1), (t0 + .02, 1), (t0 + .07, 0), (land - .06, 0), (land, 1), (e, 1)], [(0, [0, -.79, 0]), (T, [0, -.74, -.08]), (e, [0, -.79, 0])], yaw=[(0, 12 * sg), (e, 12 * sg)], heel=[(0, 2), (.12, 8), (t0, 46), (T, 55), (land - .04, 40), (land + .05, 4), (e, 2)], point=[(0, 10), (T, 50), (land, 30), (e, 10)])
    front = [.0, -.02, .20]; return stand(T, e, hips, [0, 9., .3], [(0, 3), (.12, 14), (t0, 4), (T, 2), (land + .1, 12), (e, 3)], [(0, 4), (T, 10), (e, 4)], [(T, [0, 0, 0, 1, .5]), (e, [0, 0, 0, 1, .5])], [(0, [.05, 0, 0]), (e, [.05, 0, 0])], ready=front, ext=[(0, 0), (e, 0)], left=f(1), right=f(-1), headk=.0)
def rise(ball):
    """up again from where he lies on his left side: a hand on the grass, one foot in front, over the knee. With the ball he hugs it"""
    e = 1.45; hips = [(0, [0, .19, 0]), (.22, [.02, .22, .02]), (.50, [.05, .36, .05]), (.78, [.06, .50, .10]), (1.08, [.03, .72, .20]), (e, [0, .86, .24])]
    r = [(0, 92), (.22, 78), (.50, 44), (.78, 18), (1.08, 5), (e, 0)]; tu = [(0, 32), (.3, 28), (.78, 14), (e, 0)]; le = [(0, 8), (.5, 26), (.78, 30), (1.08, 26), (e, 4)]; be = [(0, -5), (.22, -14), (.50, -12), (.78, -4), (e, 0)]; cu = [(0, 12), (.5, 16), (1.08, 14), (e, 6)]
    L = foot([(0, [-.55, 0, -.10]), (.5, [-.30, 0, -.42]), (.95, [-.02, 0, -.34]), (1.12, [.06, .06, -.02]), (1.32, [.15, 0, .26]), (e, [.15, 0, .26])], [(0, 0), (.3, 0), (.48, 1), (e, 1)], [(0, [.02, -.62, .14]), (.4, [.05, -.50, -.16]), (e, [.02, -.6, 0])], yaw=[(0, 30), (.9, 10), (e, 18)], heel=[(0, 60), (.95, 58), (1.12, 50), (1.32, 4), (e, 2)], point=[(0, 30), (.5, 40), (e, 20)])
    R = foot([(0, [-.40, 0, .40]), (.40, [-.28, 0, .42]), (e, [-.17, 0, .40])] if 0 else [(0, [-.24, 0, .44]), (e, [-.18, 0, .42])], [(0, 0), (.14, 0), (.42, 1), (e, 1)], [(0, [.06, -.56, .26]), (.3, [.02, -.44, .36]), (e, [.02, -.44, .36])], yaw=[(0, -8), (e, -14)], heel=[(0, 20), (.42, 4), (e, 2)], point=[(0, 22), (e, 10)])
    kw = dict(left=L, right=R, armup=[(0, .7), (.3, .15), (.6, 0), (e, 0)], elbow=(.55, -1, -.2))
    if ball: return Save(0, e, hips, r, tu, le, be, cu, [.62, .22, .42], HANDS, [(0, 1), (e, 1)], [(0, [1, .10, .70, .74, .50]), (.4, [1, .04, -.40, .80, .35]), (e, [1, .02, -.45, .75, .33])], [(0, [.05, .08, .11]), (.4, [.13, 0, .06]), (e, [.13, 0, .06])], headk=.6, **kw)
    kw['paths'] = {'L': curve([(0, [.72, .06, .34]), (.45, [.62, .05, .30]), (.62, [.55, .10, .30]), (.95, [.42, .55, .42]), (e, [.36, .86, .52])]), 'R': curve([(0, [.70, .12, .52]), (.25, [.34, .06, .52]), (.42, [.30, .06, .50]), (.62, [.06, .40, .56]), (.95, [-.24, .66, .56]), (e, [-.36, .86, .52])])}
    return Save(0, e, hips, r, tu, le, be, cu, [.62, .22, .42], HANDS, [(0, 1), (e, 1)], [(0, [1, 0, 0, 1, .4]), (e, [1, 0, 0, 1, .4])], [(0, [.1, 0, 0]), (e, [.1, 0, 0])], headk=.3, **kw)
SAVES.update(rise=lambda: rise(False), rise_ball=lambda: rise(True))
SAVES.update(catch=catch, catch_high=catch_high, scoop=scoop, tip=tip, hop=hop, dive_near=lambda: dive(1.02, .52, .42, 74, body=.84, off=.5, ypush=.60, push=.24, low=1, step=.06, slide=.12))
def held(P, Q, h):
    """the middle of a ball that both hands hold in picture h"""
    X = fk(P[h:h+1], Q[h:h+1])[0]; f = [X[k] + qrot(Q[h:h+1, k], unit(OFF[k])[None] * .13)[0] for k in (9, 13)]; return (f[0] + f[1]) / 2
def look(names, out, frames=None, wide=16.0, high=2.9, turn=-90, **o):
    rows = []
    for n in names:
        s = SAVES[n](); P, Q = s.make(); p = piece(P, Q, 0, None, win=31, root=lambda y, x: (np.zeros(len(y)), x)); X = fk(P, Q); h = int(round(s.hit * FPS)); fr = frames or ([int(k * (p['n'] - 1) / 9) for k in range(10)] if h < 3 else None) or [0, int(h * .3), int(h * .55), int(h * .75), int(h * .9), h, h + 3, h + 6, h + 10, min(p['n'] - 1, h + 18)]
        m = (X[h, 9] + X[h, 13]) / 2; low = X[:, :, 1].min(1); k = X[:, :, 1].argmin(1); print(n, 'n', p['n'], 'hit', h, 'hands at hit', m.round(2), 'ball', s.ball.round(2), 'lowest %.2f at %d joint %s' % (low.min(), low.argmin(), BONES[k[low.argmin()]]), 'speed of hips', np.abs(np.gradient(P[:, 0]) * 30).max().round(1), 'highest hips', P[:, 1].max().round(2))
        row = []
        for i, j in enumerate(fr):
            y = np.radians(turn); z0 = .7 + i * wide / len(fr); row.append((0, z0, y, p['hip'][j], p['q'][j], (0, s.ball[1], z0 + s.ball[0] - P[j, 0]) if j == h and turn == -90 else None))
        rows.append(row)
    show(rows, out, wide=wide, high=high, **o)
if __name__ == '__main__':
    look(sys.argv[3:] or list(SAVES), sys.argv[1], turn=float(sys.argv[2]))

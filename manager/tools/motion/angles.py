# the angles of a double step: thigh and knee in the side view, where the foot is, when it stands
from base import *
def side(h, q):
    W = world(q); X = fk(h, W); n = len(q); inv = qinv(W[:, 0]); d = lambda a, b: X[:, b] - X[:, a]
    out = {}
    for s, (a, b, c, t) in LEG.items():
        th = d(a, b); ca = d(b, c); f = np.degrees(np.arctan2(th[:, 2], -th[:, 1])); g = np.degrees(np.arctan2(ca[:, 2], -ca[:, 1])); out[s] = dict(thigh=f, knee=(f - g), toe=X[:, t], ank=X[:, c], hip=X[:, a])
    tr = X[:, 4] - X[:, 0]; out['lean'] = np.degrees(np.arctan2(tr[:, 2], tr[:, 1])); return out
def stand(c):
    """phase (of a double step) at which the left foot comes down and leaves"""
    o = side(c['h'], c['q'])['L']; n = len(c['q']); toe = o['toe']; ank = o['ank']; vz = (np.roll(toe[:, 2], -1) - np.roll(toe[:, 2], 1)) / (2 * c['T'] / n); low = np.minimum(toe[:, 1], ank[:, 1] - .075)
    on = (low < .035) & (vz < -.55 * c['v']); return on, vz, low
if __name__ == '__main__':
    D = {c['n']: c for c in np.load('cycles.npy', allow_pickle=True)}
    for n in sys.argv[1:]:
        c = D[n]; on, vz, low = stand(c); o = side(c['h'], c['q']); L = o['L']; N = len(on); k = np.where(on)[0]; k = np.where(k > N * .7, k - N, k)
        print(f"{n:7s} v {c['v']:.2f} T {c['T']:.3f} stands {k.min()/N:+.3f}..{k.max()/N:+.3f} duty {on.sum()/N*2:.2f} foot goes {vz[on].mean():.1f}  thigh {L['thigh'].min():.0f}..{L['thigh'].max():.0f} knee {L['knee'].min():.0f}..{L['knee'].max():.0f} lean {o['lean'].mean():.0f}  toe z {L['toe'][on][:,2].max():.2f}..{L['toe'][on][:,2].min():.2f}")

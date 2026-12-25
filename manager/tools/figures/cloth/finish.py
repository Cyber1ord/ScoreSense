import sys, pickle; sys.path.insert(0, '/tmp/cloth')
from togame import *
Z = pickle.load(open('/tmp/cloth/kit_final.pkl', 'rb')); kit = Z['kit']; what = sys.argv[2] if len(sys.argv) > 2 else 'body'
sl = sleeve(kit['u']) & (kit['k'] == 1); two = {**kit, 'k': np.where(sl, 2, kit['k'])}                                                  # the old steps ask for the sleeves by number
def skin_():
    m = BP.L('skin'); m['p'] = trained(m['p'], full(m), B); P, I = m['p'], m['i']; keep = np.zeros(len(I), bool); S = kit['p'][sl]
    for side, a, b in ((1, 7, 8), (-1, 11, 12)):
        ax = B[b] - B[a]; ax = ax / np.linalg.norm(ax); t = lambda q: (q - B[a]) @ ax; end = t(S[S[:, 0] * side > 0]).max(); f = P[I]; keep |= (f[:, :, 0].mean(1) * side > .17) & (t(f).max(1) > end - .085) & (f[:, :, 1].mean(1) > .62); w_ = (P[:, 0] * side > .15) & (P[:, 1] > .9); v = t(P[w_]); c = B[a] + v[:, None] * ax; g = 1 - .26 * st(end - .012, end - .065, v); P[w_] = c + (P[w_] - c) * g[:, None]
    hem = kit['p'][kit['k'] == 3][:, 1].min() + .03
    for side, a, b in ((1, 14, 15), (-1, 18, 19)): w_ = (P[:, 0] * side > 0) & (P[:, 1] < .80) & (abs(P[:, 0]) < .3); u = np.clip((P[w_, 1] - B[b][1]) / (B[a][1] - B[b][1]), 0, 1)[:, None]; c = B[b] + (B[a] - B[b]) * u; g = 1 - .20 * st(hem + .01, hem + .08, P[w_, 1]); P[w_, 0] = c[:, 0] + (P[w_, 0] - c[:, 0]) * g; P[w_, 2] = c[:, 2] + (P[w_, 2] - c[:, 2]) * g
    y = P[I][:, :, 1]; keep |= (np.abs(P[I][:, :, 0]).mean(1) < .19) & (y.max(1) > .452) & (y.min(1) < .74) & (y.mean(1) < .76); I = I[keep]; used = np.unique(I); new = np.full(len(P), -1); new[used] = np.arange(len(used)); return {**{k: m[k][used] for k in 'pubwknd'}, 'i': new[I]}
skin = skin_(); boots = BP.finer(BP.L('boots')); boots['n'] = BP.smooth(boots['p'], boots['i']); boots['u'] = np.c_[(boots['u'][:, 0] - .205) / .59, boots['u'][:, 1] / .275]
h0 = BP.neck(BP.L('head00'), kit); parts_ = [kit, skin, boots, h0]
if what == 'body':
    q = skin['d'].reshape(len(skin['p']), -1, 3); n0 = BP.smooth(skin['p'], skin['i']); skin['n'] = n0; skin['dn'] = np.stack([BP.smooth(skin['p'] + q[:, s], skin['i']) - n0 for s in range(q.shape[1])])
    for n, m in (('kit', kit), ('skin', skin), ('boots', boots)):
        s = {**m, 'p': m['p'] + q[:, 1], 'n': BP.norm(n0 + skin['dn'][1])} if n == 'skin' else m
        m['c'] = np.c_[BP.sky(s, [x for x in parts_ if x is not m]), m['k'] / 10., np.zeros((len(m['p']), 1)), np.ones(len(m['p']))]
        if n == 'kit': m['mid'], m['far'] = Z['mid'], Z['far']; m['c'][:, 2:] = np.clip(m['dist'] / .05, 0, 1)
        BP.write(n, m)
    np.savez('/tmp/cloth/neck_ring.npz', p=kit['p'], i=kit['i'], k=kit['k'], b=kit['b'], w=kit['w'])
if what == 'heads':
    smooth, sky, norm_, write = BP.smooth, BP.sky, BP.norm, BP.write
    for j in range(24):
        h = BP.neck(BP.L(f'head{j:02d}'), kit); h['n'][h['k'] != 7] = smooth(h['p'], h['i'][h['k'][h['i'][:, 0]] != 7])[h['k'] != 7]; t7 = h['k'] == 7; h['n'][t7] = norm_(h['p'][t7] - np.array([0, 1.665, -.005])); q = h['d'].reshape(len(h['p']), -1, 3); shut = {**h, 'i': h['i'][h['k'][h['i'][:, 0]] != 7]}; ao = sky(shut, [kit]); lip = (h['k'] == 6) & (np.linalg.norm(q[:, 0], axis=1) > .002) & (abs(h['p'][:, 0]) < .036) & (h['p'][:, 2] > .085); ao = np.where(lip, np.maximum(ao, .9 * sky({**shut, 'p': h['p'] + q[:, 0]}, [kit])), ao)
        live = h['i'][h['k'][h['i'][:, 0]] != 7]
        h['dn'] = np.stack([np.where((h['k'] == 7)[:, None], 0, smooth(h['p'] + q[:, s], live) - h['n']) for s in range(q.shape[1])]); h['c'] = np.c_[ao, h['k'] / 10., np.zeros((len(ao), 1)), np.ones(len(ao))]; o = np.argsort(h['k'][h['i'][:, 0]] == 7, kind='stable'); h['i'] = h['i'][o]; write(f'head{j:02d}', h, {'tufts': int((h['k'][h['i'][:, 0]] == 7).sum())}); f = BP.hair(h, j)
        if f: f['d'] = np.zeros((len(f['p']), 0)); write(f'hair{j:02d}', f, {'layers': BP.SHELLS})

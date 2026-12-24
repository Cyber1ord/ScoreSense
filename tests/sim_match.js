// Plays whole matches without a picture and prints what went wrong. Run by tests/test_sim_match.py.
const fs = require('fs'), path = require('path'), D = path.join(__dirname, '..', 'scoresense', 'sim');
global.MO = require(path.join(D, 'motion.js'));
const GAME = require(path.join(D, 'match.js')), b = fs.readFileSync(path.join(D, 'players.bin')), buf = b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), n = new DataView(buf).getUint32(0, true);
MO.init({m: JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))), buf, at: 4 + n});
const out = [];
for (const [seed, plan] of JSON.parse(process.argv[2]).entries()) {
  let r = 101 + seed * 977; Math.random = () => { r = (r * 16807) % 2147483647; return r / 2147483647 };
  const seen = [], bad = new Set(), ev = plan.map(([k, s, m]) => ({k, s, m})).sort((x, y) => x.m - y.m);
  const G = GAME.create({events: ev, names: ['Home', 'Away'], on: {note: e => { seen.push(e.k); if (Math.abs(G.clock - e.m) > .5) bad.add(e.k + ' of minute ' + e.m + ' shown at ' + G.clock.toFixed(0)) }, cap: () => {}, end: () => {}}});
  let t = 0, tail = 0, gone = [0, 0];
  while (t < 900 && tail < 3) {
    G.step(1 / 60); t += 1 / 60; if (G.done) tail += 1 / 60;
    for (const p of G.all) {
      const M = p.M;
      if (!isFinite(M.x + M.z + M.yaw + M.h[1] + M.q[20])) bad.add('not a number');
      if (!p.off && (Math.abs(M.x) > 62 || Math.abs(M.z) > 45)) bad.add('a man left the ground');
    }
    if (G.B.p && G.B.p.off) bad.add('a man sent off has the ball');
    if (G.half === 1 && G.clock > 45.5) bad.add('first half runs past 45');
    for (const s of [0, 1]) { const men = new Set(G.P[s].filter(p => !p.off)); if (men.size + G.all.filter(p => p.s === s && p.off).length !== 11 || G.P[s].length !== 11 || G.P[s].some(p => p.off)) bad.add('wrong number of men') }
    if (bad.size) break;
  }
  gone = [0, 1].map(s => G.all.filter(p => p.s === s && p.off).length);
  out.push({done: G.done, score: G.sc, seen: seen.sort(), gone, seconds: Math.round(t), bad: [...bad]});
}
console.log(JSON.stringify(out));

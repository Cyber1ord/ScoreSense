// Plays whole matches without a picture and prints what went wrong. Run by tests/test_sim_match.py.
const fs = require('fs'), path = require('path'), D = process.env.SIM_DIR || path.join(__dirname, '..', 'scoresense', 'sim');
global.MO = require(path.join(D, 'motion.js'));
const GAME = require(path.join(D, 'match.js')), b = fs.readFileSync(path.join(D, 'players.bin')), buf = b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), n = new DataView(buf).getUint32(0, true);
MO.init({m: JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))), buf, at: 4 + n});
// after the final whistle: nobody has the ball, it rolls to a stop, and nobody runs any more
function overAt(G, after, bad) {
  if (G.mode === 'play') bad.add('the play goes on after full time');
  if (G.B.p) bad.add('somebody plays on with the ball after full time');
  if (after > 4 && Math.hypot(G.B.vx, G.B.vz) > .3) bad.add('the ball still rolls long after full time');
  for (const p of G.all) if (after > 3 && !p.off && !p.M.act && Math.hypot(p.M.vx, p.M.vz) > 2) bad.add('men still run after full time');
}
const out = [], far = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
for (const [seed, plan] of JSON.parse(process.argv[2]).entries()) {
  let r = 101 + seed * 977; Math.random = () => { r = (r * 16807) % 2147483647; return r / 2147483647 };
  const seen = [], bad = new Set(), ev = plan.map(([k, s, m]) => ({k, s, m})).sort((x, y) => x.m - y.m), halves = [];
  const G = GAME.create({events: ev, fouls: [9, 9], names: ['Home', 'Away'], on: {end() {}, cap() {}, sound() {}, note: e => {
    seen.push(e.k + e.s); if (!ev.includes(e)) bad.add('something happened that was not on the list'); if (Math.abs(G.clock - e.m) > .5) bad.add(e.k + ' carries the wrong minute') }}});
  const rest_ = [];
  let t = 0, tail = 0, open = 0, rest = {x: 0, z: 0, t: 0}, half = 1, top = 0;
  while (t < 900 && tail < 9) {
    G.step(1 / 60); t += 1 / 60; if (G.done) tail += 1 / 60;
    if (G.mode === 'play') open += 1 / 60;
    if (G.half !== half) { half = G.half; halves.push(Math.round(G.clock)) }
    for (const p of G.all) {
      const M = p.M;
      if (!isFinite(M.x + M.z + M.yaw + M.h[1] + M.q[20])) bad.add('not a number');
      if (p.off) continue;
      if (Math.abs(M.x) > 62 || Math.abs(M.z) > 45) bad.add('a man left the ground');
      if (G.mode === 'play' && !M.act) top = Math.max(top, Math.hypot(M.vx, M.vz));
    }
    const B = G.B; if (!isFinite(B.x + B.y + B.z)) bad.add('the ball is nowhere');
    if (Math.abs(B.x) > 75 || Math.abs(B.z) > 60 || B.y < 0 || B.y > 30) bad.add('the ball left the ground');
    if (far(B, rest) > 1) rest = {x: B.x, z: B.z, t}; else if (t - rest.t > 14 && !G.done) bad.add('nothing happens any more');
    if (B.p && B.p.off) bad.add('a man sent off has the ball');
    if (G.half === 1 && G.clock > 45.5) bad.add('first half runs past 45');
    for (const s of [0, 1]) { const men = new Set(G.P[s].filter(p => !p.off)); if (men.size + G.all.filter(p => p.s === s && p.off).length !== 11 || G.P[s].length !== 11 || G.P[s].some(p => p.off)) bad.add('wrong number of men') }
    if (G.ht) rest_.push([B.x, B.z]);
    if (G.done) overAt(G, tail, bad);
    if (bad.size) break;
  }
  if (rest_.length && Math.hypot(rest_[rest_.length - 1][0] - rest_[0][0], rest_[rest_.length - 1][1] - rest_[0][1]) > 3) bad.add('at half time somebody plays on');
  if (top > 10) bad.add('a man ran ' + top.toFixed(1) + ' metres a second');
  out.push({done: G.done, score: G.sc, seen: seen.sort(), gone: [0, 1].map(s => G.all.filter(p => p.s === s && p.off).length), seconds: Math.round(t), open: Math.round(open), halves, passes: (G.count || {}).pass || 0, clock: Math.round(G.clock), bad: [...bad]});
}
// he skips to full time from anywhere in the match: the list is brought to its end at once, and nothing goes on afterwards
const skipped = [];
for (let i = 0; i < 6; i++) {
  let r = 7 + i * 1311; Math.random = () => { r = (r * 16807) % 2147483647; return r / 2147483647 };
  const said = [], ev = JSON.parse(process.argv[2])[0].map(([k, s, m]) => ({k, s, m})), G = GAME.create({events: ev, fouls: [9, 9], names: ['Home', 'Away'], on: {cap: x => said.push(x), note: e => said.push(e.k), end: () => said.push('end')}});
  for (let t = 0; t < 7 + i * 41; t += 1 / 60) G.step(1 / 60);
  const was = G.sc[0] + G.sc[1], rest = G.finish(); said.length = 0; const late = new Set(); for (let t = 0; t < 8; t += 1 / 60) { G.step(1 / 60); overAt(G, t, late) }
  skipped.push({late: [...late], score: G.sc, clock: G.clock, done: G.done, half: G.half, said, goals: was + rest.filter(e => e.k === 'goal').length, again: G.finish().length, open: ev.filter(e => !e.done && ['goal', 'card', 'red'].includes(e.k)).length});
}
console.log(JSON.stringify({matches: out, skipped}));

// the old match with the dice of the new one, printed the same way
const fs = require('fs'), D = '/home/claude/sports-prediction-app/scoresense/sim/'; let a = 1;
Math.random = () => { a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296 };
const b = fs.readFileSync(D + 'players.bin'), buf = b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), n = new DataView(buf).getUint32(0, true), m = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n)));
global.MO = require(D + 'motion.js'); MO.init({m, buf, at: 4 + n}); const GAME = require(D + 'match.js'); const [, , mode, seed, secs, every] = process.argv.map(Number).length ? process.argv.map((x, i) => i > 1 ? +x : x) : [];
const ev = l => l.map(([k, s, m]) => ({k, s, m}));
if (mode == 0) {
  a = seed; const G = GAME.create({events: ev([['save', 0, 6], ['corner', 0, 9], ['wide', 1, 12], ['goal', 0, 21], ['offside', 1, 25], ['card', 1, 33], ['goal', 1, 52], ['save', 1, 58], ['corner', 1, 61], ['wide', 0, 66], ['red', 0, 70], ['goal', 0, 80]]), names: ['A', 'B']}); let t = 0, nx = 0;
  while (t < secs && !G.done) { G.step(1 / 60); t += 1 / 60; if (t >= nx) { nx += every; console.log(`${t.toFixed(2)} clock ${G.clock.toFixed(4)} ball ${G.B.x.toFixed(5)} ${G.B.y.toFixed(5)} ${G.B.z.toFixed(5)} own ${G.own} dice ${a >>> 0} |` + [1, 5, 9, 14, 20].map(k => ` ${G.all[k].M.x.toFixed(4)},${G.all[k].M.z.toFixed(4)},${G.all[k].M.yaw.toFixed(3)}`).join('')) } }
} else {
  const S = Array(14).fill(0); let steps = 0, longest = 0; const t0 = performance.now();
  for (let g = 0; g < mode; g++) { a = 1000 + g; const G = GAME.create({events: ev([['save', 0, 6], ['corner', 0, 9], ['wide', 1, 12], ['goal', 0, 21], ['offside', 1, 25], ['wide', 0, 28], ['card', 1, 33], ['corner', 1, 38], ['save', 1, 41], ['goal', 1, 52], ['save', 1, 58], ['corner', 1, 61], ['wide', 0, 66], ['corner', 0, 71], ['wide', 1, 74], ['goal', 0, 80], ['save', 0, 84]]), names: ['A', 'B']}); let t = 0; while (!G.done && t < 1500) { G.step(1 / 60); t += 1 / 60; steps++ } longest = Math.max(longest, t); const N = G.count; [t, N.pass, N.passOk / N.pass * 100, N.shot, N.tackle, N.cut, N.throwin, N.goalkick, N.foul, N.turn, N.head || 0, N.play, G.ev.filter(e => !e.done).length, G.sc[0] * 10 + G.sc[1]].forEach((x, i) => S[i] += x / mode) }
  ['seconds', 'passes', 'arrived %', 'shots', 'tackles', 'cut out', 'throw-ins', 'goal kicks', 'fouls', 'ball lost', 'headers', 'in play', 'left on list', 'score'].forEach((w, i) => console.log(w.padEnd(13), S[i].toFixed(2))); console.log('one step', ((performance.now() - t0) / steps).toFixed(4), 'ms, longest match', longest.toFixed(0), 's');
}

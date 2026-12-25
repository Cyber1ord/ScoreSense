// every recorded movement as plain numbers for the engine: 30 pictures a second, hips (3) and 22 turns (x, y, z, w) a picture
const fs = require('fs'), D = '/home/claude/sports-prediction-app/scoresense/sim/', OUT = '/home/claude/sports-prediction-app/manager/people/';
global.MO = require(D + 'motion.js'); const b = fs.readFileSync(D + 'players.bin'), buf = b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), n = new DataView(buf).getUint32(0, true), m = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n)));
MO.init({m, buf, at: 4 + n}); const list = MO.DB.list, q = new Float32Array(88), h = new Float32Array(3), head = {bones: m.bones, parents: m.par, bind: m.bind, clips: {}}, parts = []; let at = 0;
for (const e of list) {
  const a = new Float32Array(e.l * 91);
  for (let f = 0; f < e.l; f++) { MO.pose(e.a + f, 0, e.a + e.l, q, h); a.set(h, f * 91); for (let k = 0; k < 22; k++) { a[f * 91 + 3 + k * 4] = q[k * 4 + 1]; a[f * 91 + 4 + k * 4] = q[k * 4 + 2]; a[f * 91 + 5 + k * 4] = q[k * 4 + 3]; a[f * 91 + 6 + k * 4] = q[k * 4] } }
  head.clips[e.n] = [at, e.l, e.k || '']; at += a.byteLength; parts.push(Buffer.from(a.buffer));
}
let j = JSON.stringify(head); while (j.length % 4) j += ' '; const l = Buffer.alloc(4); l.writeUInt32LE(j.length); fs.writeFileSync(OUT + 'moves.bin', Buffer.concat([l, Buffer.from(j), ...parts]));
console.log(list.length, 'movements', (at / 1048576).toFixed(1), 'MB', list.filter(e => /idle|cheer|clap/.test(e.n)).map(e => e.n + ':' + e.l).join(' '), JSON.stringify(m.bones));

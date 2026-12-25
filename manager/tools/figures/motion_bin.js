// the recorded movements for the C++ match: exactly the numbers of players.bin in a form that needs no JSON
const fs = require('fs'), D = '/home/claude/sports-prediction-app/scoresense/sim/', OUT = '/home/claude/sports-prediction-app/manager/data/motion.bin';
const b = fs.readFileSync(D + 'players.bin'), n = b.readUInt32LE(0), m = JSON.parse(b.slice(4, 4 + n).toString()), at = 4 + n, c = m.clips;
fs.mkdirSync('/home/claude/sports-prediction-app/manager/data', {recursive: true});
const parts = [], i32 = v => { const x = Buffer.alloc(4); x.writeInt32LE(v); parts.push(x) }, f32 = v => { const x = Buffer.alloc(4); x.writeFloatLE(v); parts.push(x) }, f64 = v => { const x = Buffer.alloc(8); x.writeDoubleLE(v); parts.push(x) }, str = (s, l) => { const x = Buffer.alloc(l); x.write(s); parts.push(x) };
i32(0x314d4d50); i32(c.n); i32(c.list.length); for (const p of m.bind) p.forEach(f32);
for (const e of c.list) { str(e.n, 32); str(e.k || '', 8); i32(e.a); i32(e.l); i32(e.hit == null ? -1 : e.hit); f64(e.dir || 0); f64(e.ball ? e.ball[0] : 0); f64(e.ball ? e.ball[1] : 0) }
for (const k of ['q', 'hip', 'root', 'con']) { const [o, , s] = c[k], z = s.reduce((a, b) => a * b, 1) * (k == 'con' ? 1 : 2); parts.push(b.slice(at + o, at + o + z)) }
const out = Buffer.concat(parts); fs.writeFileSync(OUT, out); console.log(c.n, 'pictures', c.list.length, 'movements', out.length, 'bytes', JSON.stringify(c.q), JSON.stringify(c.list.filter(e => e.k == 'kick' || e.k == 'dive').slice(0, 3)), [...new Set(c.list.map(e => e.k))].join());

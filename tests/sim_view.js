// Builds the ground and follows whole matches with every camera, without drawing a picture. Prints what it saw. Run by tests/test_sim_view.py.
const fs = require('fs'), path = require('path'), D = process.env.SIM_DIR || path.join(__dirname, '..', 'scoresense', 'sim');
let r = 11; Math.random = () => { r = (r * 16807) % 2147483647; return r / 2147483647 };
// a pretend browser: canvases that nobody looks at, pictures that arrive at once, a renderer that draws nothing
const nothing = () => new Proxy({}, {get: (o, k) => k in o ? o[k] : k === 'createImageData' ? (w, h) => ({data: new Uint8ClampedArray(w * h * 4)}) : /^create/.test(String(k)) ? () => ({addColorStop() {}}) : () => {}, set: (o, k, v) => { o[k] = v; return true }});
global.document = {createElement: () => { const c = nothing(); return {width: 1, height: 1, getContext: () => c} }};
global.window = {devicePixelRatio: 2};
global.Image = class { set src(v) { this.name = v; setTimeout(() => this.onload(), 0) } };
const T = global.THREE = {...require(path.join(D, 'three.min.js'))};
T.WebGLRenderer = class { constructor() { this.shadowMap = {} } setPixelRatio() {} setSize() {} render() {} compile() {} };
const thing = () => ({dispose() {}});
global.PL = {kit: thing, man: () => { const mesh = new T.Group(); mesh.material = thing(); mesh.skeleton = thing(); return {mesh, bones: Array.from({length: 22}, () => new T.Object3D()), u: {num: {value: new T.Vector4()}, mood: {value: new T.Vector4()}}} }};
global.MO = require(path.join(D, 'motion.js'));
const b = fs.readFileSync(path.join(D, 'players.bin')), buf = b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), n = new DataView(buf).getUint32(0, true);
MO.init({m: JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n))), buf, at: 4 + n});
const GAME = global.GAME = require(path.join(D, 'match.js')), ST = global.ST = require(path.join(D, 'stadium.js')), VIEW = require(path.join(D, 'view.js'));

const kit = (shirt, second) => ({kit: {shirt, ink: second}, keeper: {ink: second}, crowd: [shirt, second, shirt], c: shirt}), SIDES = [kit('#e20520', '#ffffff'), kit('#144992', '#ffffff')], NAMES = [['Home', 'Away'], ['HOM', 'AWA']];
const PLAN = [['goal', 0, 6], ['corner', 0, 12], ['corner', 1, 18], ['red', 1, 24], ['goal', 1, 32], ['save', 0, 38], ['corner', 0, 50], ['card', 0, 56], ['wide', 1, 62], ['corner', 1, 68], ['goal', 0, 74], ['goal', 1, 82]];

const people = V => { const list = []; V.S.traverse(o => { if (o.half) list.push(o) }); return list };
const seats = o => { const s = o.geometry.attributes.seat.array, w = o.geometry.attributes.who.array, out = []; for (let i = 0; i < s.length / 4; i++) out.push({x: s[i * 4], y: s[i * 4 + 1], z: s[i * 4 + 2], c: w[i * 4 + 2], side: w[i * 4 + 3]}); return out };

function follow(aspect, mode, seed) {
  r = seed;
  const V = VIEW.make({}, {}), seen = {}, bad = new Set(), at = new T.Vector3(); V.mode = mode;
  V.teams(SIDES, NAMES); V.size(400 * aspect, 400);
  const ev = PLAN.map(([k, s, m]) => ({k, s, m})), G = GAME.create({events: ev, fouls: [9, 9], names: NAMES[0], on: {replay: s => V.replay(s), note: e => e.k === 'goal' && V.crowd.cheer(1, e.s), sound: k => k === 'ooh' && V.crowd.cheer(.4)}});
  V.game(G); V.far = 1;
  const groups = people(V).map(o => ({o, all: seats(o)})), inside = (x, y, z) => { at.set(x, y, z).project(V.C); return Math.abs(at.x) <= 1 && Math.abs(at.y) <= 1 && at.z < 1 };
  const count = (k, ok) => { const c = seen[k] = seen[k] || [0, 0]; c[0]++; if (ok) c[1]++ };
  let was = null, view = '', since = 0, shown = 0, jump = 0, landed = 0, over = false;
  for (let i = 0; i < 900 * 30 && !(G.done && since > 200); i++) {
    if (!G.rp) for (let k = 0; k < 2; k++) { G.step(1 / 60); if (!G.done) V.keep(1 / 60); if (G.rp) break }
    const flying = V.far > 0; V.pose(1 / 30); V.shoot(1 / 30); V.C.updateMatrixWorld();
    const c = V.C.position, now = G.rp ? 'replay' : G.view; if (now !== view || (G.done && !over)) { view = now; over = G.done; since = 0 } else since++;
    if (!isFinite(c.x + c.y + c.z + V.C.fov)) { bad.add('the camera is nowhere'); break }
    if (c.y < .9 || c.y > 40 || V.C.fov < 3 || V.C.fov > 75) bad.add('the camera is too low, too high or too wide: ' + now);
    if (was && flying) jump = Math.max(jump, was.distanceTo(c));
    was = c.clone(); if (!flying && !landed) landed = i / 30;
    if (!flying && G.mode === 'play' && now === 'tv' && G.B.y < 8) count('ball ' + mode, inside(G.B.x, G.B.y, G.B.z));
    if (now === 'replay') { const b = V.rec[Math.floor(G.rp.i)]; count('ball replay', inside(b[0], b[1], b[2])) }
    if ((now === 'party' || now === 'corner') && G.star && since > 12) { const m = G.star.M; count(now + ' head', inside(m.x, 1.75, m.z)); count(now + ' feet', inside(m.x, .05, m.z)) }
    // a card: the man and the referee side by side in the picture, and the card above them
    shown = now === 'near' && G.cardup ? shown + 1 : 0;
    if (shown > 25) {
      const eye = m => { const h = MO.joint(m, 5); at.set(...h).project(V.C); return at.x }, two = [eye(G.star.M), eye(G.ref.M)], k = V.card.position;
      count('card men', two.every(x => Math.abs(x) < .8) && Math.abs(two[0] - two[1]) > .04); count('card itself', V.card.visible && inside(k.x, k.y, k.z));
    }
    // the close-up of the scorer: his face in the picture, turned to the camera, and nobody in between
    if (now === 'hero' && since > 12) {
      const m = G.star.M, h = MO.joint(m, 5, [0, .08, .02]), f = MO.joint(m, 5, [0, .08, 1]), to = [c.x - h[0], c.z - h[2]], far = Math.hypot(...to), mood = V.men[G.all.indexOf(G.star)].u.mood.value;
      count('hero head', inside(h[0], h[1] + .13, h[2]) && inside(h[0], h[1] - .2, h[2]));
      count('hero face', ((f[0] - h[0]) * to[0] + (f[2] - h[2]) * to[1]) / far / (Math.hypot(f[0] - h[0], f[2] - h[2]) || 1) > .5);
      count('hero free', G.all.every(p => { const x = p.M.x - h[0], z = p.M.z - h[2], along = (x * to[0] + z * to[1]) / far; return p === G.star || p.off || along < 0 || along > far || Math.abs(x * to[1] - z * to[0]) / far > .3 }));
      count('hero glad', mood.y > .8 && mood.x > .3 && mood.z < .1);
    }
    if (!G.rp && G.view === 'hero' && since > 12) count('others sad', G.all.every((p, n) => n > 21 || p.s === G.star.s || V.men[n].u.mood.value.z > .8));
    if (i % 20 === 0) for (const g of groups) if (g.o.visible) for (const p of g.all) if (Math.hypot(p.x - c.x, p.y + 1.2 - c.y, p.z - c.z) < 4 && inside(p.x, p.y + 1.2, p.z)) { bad.add('somebody in the stand is in front of the lens: ' + now); break }
  }
  return {seen, bad: [...bad], jump, landed, done: G.done, end: [V.far, was.x, was.y, was.z]};
}

(async () => {
  await ST.load({grass: 'g', tuft: 't', crowd: 'c'});
  const V = VIEW.make({}, {}); V.teams(SIDES, NAMES);
  const groups = people(V), all = groups.map(seats), first = JSON.stringify(all.map(a => a.slice(0, 50))), staff = all.flat().filter(p => p.side === 2), fans = all.flat().filter(p => p.side !== 2);
  // d = metres behind the front wall: below nought somebody would stand on the grass
  const behind = p => { const x = Math.abs(p.x) - ST.LX + ST.ROUND, z = Math.abs(p.z) - ST.LZ + ST.ROUND; return (x > 0 && z > 0 ? Math.hypot(x, z) : Math.max(x, z)) - ST.ROUND };
  const rise = p => { const d = behind(p), t = ST.TIER[d < ST.TIER[1].d ? 0 : 1]; return t.y + Math.floor((d - t.d) / t.deep) * t.up };
  const ground = {fans: fans.length, staff: staff.length, guests: fans.filter(p => p.side === 1).length, strays: fans.filter(p => p.side === 1 && !(p.x > 45 && p.z < 3)).length, onGrass: fans.filter(p => behind(p) < .4).length, floating: fans.filter(p => Math.abs(rise(p) - p.y) > .01).length, staffOut: staff.filter(p => behind(p) > 0 || (Math.abs(p.x) < 57.2 && Math.abs(p.z) < 38.6)).length};
  // the lamps of the boards after a goal, and the pose of the crowd
  V.crowd.cheer(1, 1); let joy = null; V.S.traverse(o => { if (o.half) joy = o.material.uniforms.joy.value }); ground.glad = [joy.x, joy.y];
  for (let i = 0; i < 300; i++) V.crowd.step(1 / 30); ground.calm = [joy.x, joy.y];
  V.simple(); ground.thin = groups.reduce((n, o) => n + o.geometry.instanceCount, 0);
  V.teams(SIDES, NAMES); const again = people(V); ground.same = JSON.stringify(again.map(seats).map(a => a.slice(0, 50))) === first; ground.stillThin = again.reduce((n, o) => n + o.geometry.instanceCount, 0); ground.old = groups.some(o => again.includes(o));
  console.log(JSON.stringify({ground, wide: follow(2.17, 'tv', 41), page: follow(1.12, 'tv', 97), near: follow(2.17, 'near', 153)}));
})();

// The Simulator page. First the team picker, then the match: one of the 10,000 matches the app has already played in numbers is acted out in 3D.
// The picture never decides anything. Without 3D, or when something in it breaks, the same match is told in words.
(function () {
const $ = i => document.getElementById('ms-' + i), rn = (a, b) => a + Math.random() * (b - a);
const make = (tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; return e };

// ---- the team picker
const form = $('form'), C = JSON.parse($('clubs').textContent), plain = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const shut = keep => two.forEach(i => { if (i != keep) i.nextElementSibling.hidden = true });
const CLUBS = C.c.map(c => ({name: c[0], league: C.l[c[1]], find: [c[0], ...c.slice(2)].map(plain)})), two = [$('home'), $('away')], play = $('play'), said = play.textContent;
function offer(input) {
  const box = input.nextElementSibling, q = plain(input.value.trim()), hit = [];
  shut(input); box.textContent = '';
  if (q.length > 1) CLUBS.forEach((c, i) => {
    let best = 9;
    for (const f of c.find) best = Math.min(best, f == q ? 0 : f.startsWith(q) ? 1 : f.includes(' ' + q) ? 2 : f.includes(q) ? 3 : 9);
    if (best < 9) hit.push([best, i, c]);
  });
  hit.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  for (const [, , c] of hit.slice(0, 6)) {
    const b = make('button', c.name);
    b.type = 'button'; b.tabIndex = -1; b.append(make('small', c.league));
    b.onclick = () => { input.value = c.name; box.hidden = true; const next = two.find(x => !x.value); if (next) next.focus(); else input.blur() };
    box.append(b);
  }
  box.hidden = !hit.length;
}
for (const i of two) { i.addEventListener('input', () => offer(i)); i.addEventListener('focus', () => { i.select(); shut() }) }
document.addEventListener('click', e => { if (!e.target.closest('.ms-in')) shut() });
form.addEventListener('submit', () => { play.textContent = 'Playing 10,000 matches…' });
window.addEventListener('pageshow', () => { play.textContent = said });
$('swap').onclick = () => { [two[0].value, two[1].value] = [two[1].value, two[0].value]; if ($('data') && two[0].value && two[1].value) { play.textContent = 'Playing 10,000 matches…'; form.submit() } };
if ($('list')) $('list').onchange = e => { if (e.target.value) { play.textContent = 'Playing 10,000 matches…'; location.href = '/sim?' + e.target.value } };

// ---- one match out of the 10,000
if (!$('data')) return;
const D = JSON.parse($('data').textContent), host = document.getElementById('ms'), url = f => '/sim3d/' + f + '?v=' + encodeURIComponent(D.v), who = s => s ? D.a : D.h;
const PARTS = ['three.min.js', 'players.js', 'motion.js', 'stadium.js', 'match.js', 'view.js'], TEST = /[?&]test/.test(location.search);
const ROWS = {goals: 'Goals', shots: 'Shots', on: 'On target', corners: 'Corners', yellow: 'Yellow cards', red: 'Red cards', offsides: 'Offsides', fouls: 'Fouls', ball: 'Ball share'};
const LINE = {goal: 'Goal, ', save: 'Shot saved, ', wide: 'Shot off target, ', corner: 'Corner, ', card: 'Yellow card, ', red: 'Red card, ', offside: 'Offside, '};
const ICON = Object.fromEntries(Object.entries({pause: 'M7 5h4v14H7zM13 5h4v14h-4z', play: 'M8 5l11 7-11 7z', skip: 'M4 6l7 6-7 6zM11 6l7 6-7 6zM18 6h2v12h-2z', next: 'M12 5V2L7 6l5 4V7a5 5 0 1 1-5 5H5a7 7 0 1 0 7-7z'}).map(([k, d]) => [k, `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg>`]));
let turn = -1, now, all, ev, V, G, speed = 1, pause = false, mode = 'tv', last = 0, slow = 0, frames = 0, capEnd = 0, dead = false, ended = 0, touched = 0;      // ended = when the final whistle went, touched = when somebody last touched the picture
const n = (k, s) => now[D.keys.indexOf(k) * 2 + s];
function draw() {
  now = D.g[turn = (turn + 1) % D.g.length]; all = [];
  for (const s of [0, 1]) {
    const add = (k, times) => { while (times-- > 0) all.push({k, s, m: Math.random() < D.share ? rn(1.5, 44.9) : rn(45.5, 89)}) };
    add('goal', n('goals', s)); add('save', n('on', s) - n('goals', s)); add('wide', n('shots', s) - n('on', s)); add('corner', n('corners', s));
    add('card', n('yellow', s)); add('red', n('red', s)); add('offside', n('offsides', s));
  }
  all.sort((a, b) => a.m - b.m);
  ev = all;
}
function line(e, score) {
  const li = make('li'), b = make(e.k == 'goal' ? 'b' : 'span', LINE[e.k] + who(e.s) + (e.k == 'goal' ? '  ' + score.join(' – ') : ''));
  li.append(make('span', Math.min(90, Math.ceil(e.m)) + "'", 'm'), b);
  return li;
}
function table() {
  const box = $('stats'), t = make('table', null, 'ms-ft ms-tb'), h = make('tr'), score = [n('goals', 0), n('goals', 1)];
  h.append(make('th', D.h), make('th'), make('th', D.a)); t.append(h);
  for (const k of D.keys) { const r = make('tr'), u = k == 'ball' ? '%' : ''; r.append(make('td', n(k, 0) + u), make('td', ROWS[k]), make('td', n(k, 1) + u)); t.append(r) }
  box.textContent = '';
  box.append(make('h3', 'Full time'), t, make('p', 'This score came up in ' + (D.seen[score.join('-')] || 0).toLocaleString('en') + ' of the ' + D.n.toLocaleString('en') + ' matches. The film shows every goal and every card, and part of the rest. The table counts the whole match.', 'mut'));
}

// ---- without 3D: the same match in words
function words(why) {
  dead = true; SND.set(false); full(false);
  host.textContent = '';
  host.append(make('div', why, 'msg'), Object.assign(make('ul', null, 'ms-feed'), {id: 'ms-feed'}), Object.assign(make('div'), {id: 'ms-stats'}), Object.assign(make('button', 'Next match', 'go'), {id: 'ms-new', type: 'button', style: 'width:100%;min-height:46px;margin-top:10px'}));
  const tell = () => { const sc = [0, 0], f = $('feed'); f.textContent = ''; for (const e of all) { if (e.k == 'goal') sc[e.s]++; if (e.k == 'goal' || e.k == 'red' || e.k == 'card') f.append(line(e, sc)) } table() };
  if (!now) draw();
  tell(); $('new').onclick = () => { draw(); tell() };
}

// ---- the sound: a crowd made of noise, and a whistle
const SND = {on: false, ac: null,
  init() {
    const A = window.AudioContext || window.webkitAudioContext; if (!A) return;
    const a = this.ac = new A(), len = a.sampleRate * 3, b = a.createBuffer(1, len, a.sampleRate), d = b.getChannelData(0); let l = 0;
    for (let i = 0; i < len; i++) { l = l * .86 + (Math.random() * 2 - 1) * .14; d[i] = l * 2.2 }
    for (let i = 0; i < 4000; i++) { const u = i / 4000; d[i] = d[i] * u + d[len - 4000 + i] * (1 - u) }
    const mk = (f, q, g) => { const s = a.createBufferSource(), F = a.createBiquadFilter(), g_ = a.createGain(); s.buffer = b; s.loop = true; s.playbackRate.value = rn(.8, 1.2); F.type = 'bandpass'; F.frequency.value = f; F.Q.value = q; g_.gain.value = g; s.connect(F); F.connect(g_); g_.connect(this.out); s.start(0, Math.random() * 2); return {F, g: g_} };
    this.out = a.createGain(); this.out.gain.value = .55; this.out.connect(a.destination); mk(420, .5, .20); mk(900, .8, .07); this.roar = mk(680, .45, 0);
  },
  set(v) { this.on = v; if (v && !this.ac) { this.init(); if (ended) this.hush() } if (this.ac) v ? this.ac.resume() : this.ac.suspend() },
  fade(to, after, by) { if (this.out) { const g = this.out.gain, t = this.ac.currentTime; g.cancelScheduledValues(t); g.setTargetAtTime(to, t + after, by) } },
  hush() { this.fade(0, 4, .8) }, wake() { if (this.on && this.ac) this.ac.resume(); this.fade(.55, 0, .2) },
  play(k) {
    if (!this.on || !this.ac) return;
    const a = this.ac, t = a.currentTime, g = this.roar.g.gain, f = this.roar.F.frequency;
    if (k == 'goal') { g.cancelScheduledValues(t); g.setTargetAtTime(1.15, t, .10); g.setTargetAtTime(0, t + 2.6, 1.5); f.setTargetAtTime(900, t, .2); f.setTargetAtTime(620, t + 2, 1) }
    else if (k == 'ooh') { g.cancelScheduledValues(t); g.setTargetAtTime(.5, t, .09); g.setTargetAtTime(0, t + .5, .45); f.setValueAtTime(820, t); f.setTargetAtTime(430, t + .2, .4) }
    else if (k == 'kick' || k == 'shot') {
      const o = a.createOscillator(), v = a.createGain(), big = k == 'shot'; o.frequency.setValueAtTime(big ? 190 : 150, t); o.frequency.exponentialRampToValueAtTime(55, t + .07); v.gain.setValueAtTime(big ? .5 : .16, t); v.gain.exponentialRampToValueAtTime(.001, t + (big ? .12 : .08)); o.connect(v); v.connect(this.out); o.start(t); o.stop(t + .14);
    }
    else for (let i = 0, times = k == 'end' ? 3 : 1; i < times; i++) {
      const s = t + i * .42, d = i == times - 1 && times > 1 ? .8 : .32, g_ = a.createGain();
      g_.gain.setValueAtTime(0, s); g_.gain.linearRampToValueAtTime(.11, s + .02); g_.gain.setValueAtTime(.11, s + d - .05); g_.gain.linearRampToValueAtTime(0, s + d); g_.connect(this.out);
      for (const h of [2350, 2480]) { const o = a.createOscillator(), l = a.createOscillator(), L = a.createGain(); o.frequency.value = h; l.frequency.value = 38; L.gain.value = 60; l.connect(L); L.connect(o.frequency); o.connect(g_); o.start(s); l.start(s); o.stop(s + d); l.stop(s + d) }
    }
  }};

// ---- the 3D match
function cap(text, cls) { $('cap').textContent = text; $('cap').className = 'ms-cap on k-' + (cls || 'say'); capEnd = performance.now() + (cls == 'goal' || cls == 'red' ? 4200 : 2300) }
function row(e) { $('feed').prepend(line(e, G.sc)); while ($('feed').children.length > 4) $('feed').lastChild.remove() }
function note(e) {
  const c = D.k[e.s].c, [r, g, b] = [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)); $('cap').style.setProperty('--c', c); $('cap').style.setProperty('--i', r * .3 + g * .59 + b * .11 > 150 ? '#0b1311' : '#ffffff');      // letters that can be read on the club's colour
  cap(e.k == 'save' ? 'Great save! ' + who(e.s) + ' denied' : LINE[e.k] + who(e.s), e.k);
  if (e.k == 'goal') $('cap').replaceChildren(make('b', 'GOAL!'), ' ', make('span', who(e.s) + ' ' + G.sc.join('\u00a0–\u2060\u00a0')));
  if (e.k == 'goal') { $('sc').textContent = G.sc.join(' – '); V.crowd.cheer(1, e.s) }
  row(e);
}
function start() {
  draw(); $('sc').textContent = '0 – 0'; $('feed').textContent = ''; $('stats').textContent = ''; over(false); $('cap').className = 'ms-cap';
  if (!V.men.length) V.teams(D.k, [[D.h, D.a], D.x]);                                       // the same men and shirts play every match of the pair
  G = GAME.create({events: ev, fouls: [n('fouls', 0), n('fouls', 1)], share: n('ball', 0) / 100, names: [D.h, D.a], on: {note, cap: (t, s) => cap(s >= 0 ? t + ', ' + who(s) : t), sound: k => { SND.play(k); if (k == 'ooh') V.crowd.cheer(.4) }, end: () => over(true), replay: s => V.replay(s)}});
  V.game(G); window.SIM = {G, V, ev, all, now};
}
// at the end the skip button of the full screen starts the next match
function over(v) {
  ended = v ? performance.now() : 0; hold(false);
  if (v) { const [a, b] = G.sc; V.crowd.cheer(a == b ? .3 : .85, a == b ? undefined : a > b ? 0 : 1); table(); cap('Full time: ' + D.h + ' ' + G.sc.join(' – ') + ' ' + D.a); capEnd = 0; SND.hush() } else SND.wake();       // the result stays in the picture until the next match
  $('skip').disabled = $('pau').disabled = $('pau2').disabled = v; $('skip2').innerHTML = v ? ICON.next : ICON.skip; $('skip2').setAttribute('aria-label', v ? 'Next match' : 'Skip to full time');
}
// in full screen the buttons leave the picture three seconds after the last touch. The next touch brings them back, and only then can they be pressed
function wake() { touched = performance.now(); $('stage').classList.remove('idle') }
function hold(v) { pause = v; wake(); $('pau').textContent = v ? 'Play' : 'Pause'; $('pau2').innerHTML = v ? ICON.play : ICON.pause; $('pau2').setAttribute('aria-label', v ? 'Play' : 'Pause') }
function skip() {
  const sc = G.sc.slice();
  for (const e of G.finish()) { if (e.k == 'goal') sc[e.s]++; $('feed').prepend(line(e, sc)); while ($('feed').children.length > 4) $('feed').lastChild.remove() }
  $('sc').textContent = G.sc.join(' – '); over(true);
}
function tick(dt) { const steps = Math.max(1, Math.round(dt * 60)); if (!G.rp) for (let i = 0; i < steps; i++) { G.step(dt / steps); if (!G.done) V.keep(dt / steps); if (G.rp) break } }
function paint(dt) {
  const b = $('stage'); V.size(b.clientWidth, b.clientHeight); V.mode = mode; V.pose(dt); V.shoot(dt);
  const c = G.done ? 'FT' : G.ht ? 'HT' : Math.max(1, Math.ceil(G.clock)) + "'"; V.crowd.write($('sc').textContent, c); V.draw();
  map(performance.now()); $('cut').style.opacity = G.fade ? 1 : 0; $('tag').style.visibility = G.rp ? 'visible' : 'hidden';
  if ($('ck').textContent != c) $('ck').textContent = c;
  b.classList.toggle('idle', performance.now() - touched > 3000 && !G.done && document.body.classList.contains('ms-big'));
  if (capEnd && performance.now() > capEnd) { capEnd = 0; $('cap').classList.remove('on') }
}
// the small map: where all 22 men and the ball are
let mapAt = 0;
function map(t) {
  if (t - mapAt < 80 && t >= mapAt) return; mapAt = t;
  const c = $('map'), x = c.getContext('2d'), W = c.width, H = c.height, k = (W - 16) / 105, px = v => W / 2 + v * k, pz = v => H / 2 + v * k;
  c.style.opacity = V.far || G.rp || G.view != 'tv' || G.done || $('cap').matches('.on.k-goal') ? 0 : 1;
  x.clearRect(0, 0, W, H); x.fillStyle = 'rgba(8,20,14,.32)'; x.fillRect(0, 0, W, H); x.strokeStyle = 'rgba(255,255,255,.42)'; x.lineWidth = 1.5;
  x.strokeRect(px(-52.5), pz(-34), 105 * k, 68 * k); x.beginPath(); x.moveTo(px(0), pz(-34)); x.lineTo(px(0), pz(34)); x.moveTo(px(9.15), pz(0)); x.arc(px(0), pz(0), 9.15 * k, 0, 7); x.stroke();
  for (const s of [-1, 1]) x.strokeRect(px(s > 0 ? 36 : -52.5), pz(-20.15), 16.5 * k, 40.3 * k);
  for (const p of G.all) { if (p.off || p.ref) continue; x.fillStyle = D.k[p.s].c; x.strokeStyle = 'rgba(0,0,0,.7)'; x.lineWidth = 1; x.beginPath(); x.arc(px(p.M.x), pz(p.M.z), 5, 0, 7); x.fill(); x.stroke() }
  x.fillStyle = '#ffffff'; x.strokeStyle = '#000000'; x.lineWidth = 1.5; x.beginPath(); x.arc(px(G.B.x), pz(G.B.z), 3.6, 0, 7); x.fill(); x.stroke();
}
// a slower phone: first no standing blades of grass, then fewer dots, then round shadows in place of real ones, then fewer dots still. Never sharper again once the shadows had to go
function care(f) {
  if (f > .030) { if (V.lush) V.lush = false; else if (V.ratio > 1) V.ratio = Math.max(1, V.ratio - .35); else if (!V.flat) V.simple(); else if (V.ratio > .7) V.ratio = .7 }
  else if (f < .0178 && V.ratio < V.max && !V.flat) V.ratio = Math.min(V.max, V.ratio + .2);
}
function loop(t) {
  if (dead) return;
  const over_ = ended && t - ended > 7000;                                 // seven seconds after the final whistle the match is finished: the picture stands and nothing is worked out any more
  if (over_) { if (SND.ac && SND.ac.state == 'running') SND.ac.suspend(); setTimeout(() => requestAnimationFrame(loop), 250) } else requestAnimationFrame(loop);
  if (document.hidden) { last = t; return }
  const raw = (t - last) / 1000, dt = Math.min(.05, raw || 0); last = t;
  try {
    if (pause || over_) { const b = $('stage'); if (b.clientWidth != V.w || b.clientHeight != V.h) paint(0); return }
    const v = G.done ? 1 : speed; tick(dt * v); paint(dt * (G.rp ? 1 : v));
  } catch (e) { console.log(e.stack); return words('The 3D match stopped, so here is the match in words.') }
  if (raw < .5 && !V.far) { slow += raw; if (++frames == 90) { care(slow / 90); slow = frames = 0 } }
}
// full screen: the phone's back button leaves it, and not the page. A phone held upright gets the picture turned on its side
const turn_ = () => document.body.classList.toggle('ms-turn', document.body.classList.contains('ms-big') && window.innerHeight > window.innerWidth);
window.addEventListener('resize', turn_);
function full(on) {
  if (document.body.classList.contains('ms-big') == on) return;
  document.body.classList.toggle('ms-big', on); turn_(); if ($('stage')) wake(); if ($('full')) $('full').setAttribute('aria-label', on ? 'Leave full screen' : 'Full screen');
  if (on) { history.pushState({ms: 1}, ''); if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen().catch(() => {}) }
  else { if (document.fullscreenElement) document.exitFullscreen(); if (history.state && history.state.ms) history.back() }
}
window.addEventListener('popstate', () => { if (document.body.classList.contains('ms-big')) { document.body.classList.remove('ms-big'); turn_(); if (document.fullscreenElement) document.exitFullscreen() } });

async function open3d() {
  $('go').hidden = true;
  const c = document.createElement('canvas');
  if (!(c.getContext('webgl2') || c.getContext('webgl')) || /[?&]words/.test(location.search)) return words('This phone cannot show 3D, so here is the match in words.');
  host.innerHTML = `<div class="ms-stage" id="ms-stage"><canvas id="ms-cv" role="img" aria-label="Football match with 3D players"></canvas><div class="ms-shade"></div><div class="ms-cut" id="ms-cut"></div>
<div class="ms-bug"><span class="t" id="ms-hn"></span><span class="s" id="ms-sc">0 – 0</span><span class="t" id="ms-an"></span><span class="c" id="ms-ck">1'</span></div><canvas class="ms-map" id="ms-map" width="236" height="156" aria-hidden="true"></canvas><div class="ms-tag" id="ms-tag">Replay</div><div class="ms-cap" id="ms-cap" role="status"></div>
<div class="ms-ctl"><button type="button" id="ms-spd2" aria-label="Speed">1×</button><button type="button" id="ms-pau2" aria-label="Pause">${ICON.pause}</button><button type="button" id="ms-skip2" aria-label="Skip to full time">${ICON.skip}</button></div>
<button type="button" id="ms-full" aria-label="Full screen"><svg viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button><div class="ms-load" id="ms-load">Getting the players ready…</div></div>
<div class="ms-row four"><button type="button" id="ms-cam">TV view</button><button type="button" id="ms-spd">Speed 1×</button><button type="button" id="ms-snd">Sound off</button><button type="button" id="ms-pau">Pause</button></div>
<div class="ms-row"><button type="button" class="go" id="ms-new">Next match</button><button type="button" id="ms-skip">Skip to full time</button></div><ul class="ms-feed" id="ms-feed"></ul><div id="ms-stats"></div>`;
  [['hn', 0], ['an', 1]].forEach(([i, s]) => { $(i).textContent = D.x[s]; $(i).style.setProperty('--c', D.k[s].c) });
  host.querySelectorAll('.ms-row button').forEach(b => { b.disabled = true });
  if (!TEST) $('stage').scrollIntoView({block: 'center', behavior: 'smooth'});
  try {
    for (const f of PARTS) if (!(f == 'three.min.js' && window.THREE)) await new Promise((yes, no) => { const s = document.createElement('script'); s.src = url(f); s.onload = yes; s.onerror = () => no(new Error('missing ' + f)); document.head.append(s) });
    const file = async f => { const r = await fetch(url(f)); if (!r.ok) throw new Error(f + ' ' + r.status); return r.arrayBuffer() };
    MO.init(await PL.load({bin: () => file('players.bin'), body: url('body.webp'), nor: url('nor.webp'), heads: url('heads.webp'), part: url('part.png')}));
    await ST.load({grass: url('grass.webp'), tuft: url('tuft.png'), crowd: url('crowd.webp')});
    V = VIEW.make($('cv'), {keep: TEST}); V.max = V.ratio = Math.min(2, window.devicePixelRatio || 1);
    start(); V.warm(); paint(.01);
  } catch (e) { console.log(e.stack); return words('The 3D match could not start on this phone, so here is the match in words.') }
  $('load').remove(); host.querySelectorAll('.ms-row button').forEach(b => { b.disabled = false });
  $('new').onclick = start; $('skip').onclick = () => { if (!G.done) skip() };
  $('cam').onclick = () => { mode = mode == 'tv' ? 'near' : 'tv'; $('cam').textContent = mode == 'tv' ? 'TV view' : 'Close view' };
  $('spd').onclick = () => { speed = speed == 4 ? 1 : speed * 2; $('spd').textContent = 'Speed ' + speed + '×'; $('spd2').textContent = speed + '×' };
  $('snd').onclick = () => { SND.set(!SND.on); $('snd').textContent = 'Sound ' + (SND.on ? 'on' : 'off') };
  $('pau').onclick = () => hold(!pause);
  for (const k of ['spd', 'pau', 'skip']) $(k + '2').onclick = () => { if (k == 'skip' && G.done) return start(); $(k).click() };
  $('full').onclick = () => full(!document.body.classList.contains('ms-big'));
  let first = false;                                                       // the touch that brings the buttons back must not press one of them
  const b = $('stage');
  b.addEventListener('pointerdown', () => { first = b.classList.contains('idle'); wake() });
  b.addEventListener('click', e => { if (first) { first = false; e.stopPropagation() } }, true);
  b.addEventListener('pointermove', wake); b.addEventListener('focusin', wake);
  document.addEventListener('visibilitychange', () => { if (SND.on && SND.ac) document.hidden ? SND.ac.suspend() : SND.ac.resume() });
  if (TEST) { window.SIM_film = () => { tick(1 / 30); paint(1 / 30) }; window.SIM_go = (s, d) => { for (let t = 0; t < s; t += 1 / 30) { tick(1 / 30); V.pose(1 / 30); V.shoot(1 / 30) } if (d !== 0) paint(1 / 30) }; window.SIM_care = care; return }
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) { hold(true); V.calm = true }
  else V.far = 1;                                                          // the first match opens with a flight over the ground
  last = performance.now(); requestAnimationFrame(loop);
}
$('go').onclick = open3d;
})();

// The match. Every man decides for himself: the one on the ball looks for a free team-mate, a way past or a shot; his team-mates move to where they can get it; the others press,
// cover and mark. Nothing in the play is acted from a script, except where the rules stop it (corner, throw-in, card, goal). A director watches over the numbers: a shot gets one of
// the endings that are still on the list, and the side whose goal is due gets a little help. So the match ends with exactly the score the app worked out, and never shows more of
// anything than the table says.   Lengths are metres, times seconds, x along the pitch, z across it (towards the camera), s = 0 home, 1 away.
var GAME = (function () {
  const MO_ = typeof MO != 'undefined' ? MO : require('./motion.js'),
    {wrap, Mover, DB, carry, joint} = MO_;
  const rn = (a, b) => a + Math.random() * (b - a),
    pick = a => a[Math.floor(Math.random() * a.length)],
    cl = (v, a, b) => (v < a ? a : v > b ? b : v),
    H = Math.hypot,
    at = Math.atan2,
    PI = Math.PI,
    sig = x => 1 / (1 + Math.exp(-x));
  const L = 52.5,
    W = 34,
    R = 0.112,
    NUM = [1, 2, 5, 6, 3, 4, 8, 10, 7, 9, 11];

  // ---- where a man belongs. Metres from his own goal line and to his right; b, w = the ball seen the same way; d = his side (1 right, -1 left)
  const LINEUP = {
    '4-3-3': ['gk', 'fb+', 'cb+', 'cb-', 'fb-', 'dm', 'cm+', 'cm-', 'wg+', 'st', 'wg-'],
    '4-2-3-1': ['gk', 'fb+', 'cb+', 'cb-', 'fb-', 'hm+', 'hm-', 'am', 'wg+', 'st', 'wg-'],
    '4-4-2': ['gk', 'fb+', 'cb+', 'cb-', 'fb-', 'hm+', 'hm-', 's2-', 'wm+', 'st+', 'wm-']
  };
  const wide = (b, w) => b > 74 && Math.abs(w) > 14; // the ball is out wide near their goal: men into the box
  const ATTACK = {
    // l = the line behind which he would be offside
    cb: (b, w, d) => [cl(b - 16, 12, 56), d * (b < 40 ? 12 : 9) + 0.15 * w],
    fb: (b, w, d) => (w * d > 5 ? [cl(b + 4, 20, 84), d * 28] : [cl(b - 9, 18, 72), d * (b > 60 ? 16 : 22)]),
    dm: (b, w) => [cl(b - 8, 22, 76), 0.35 * w],
    hm: (b, w, d) => [cl(b - (w * d > 0 ? 7 : 3), 24, 80), d * 7.5 + 0.28 * w],
    cm: (b, w, d, l) => (wide(b, w) ? (w * d > 0 ? [84, d * 9] : [90, d * 6]) : [cl(b + (w * d > 0 ? 9 : 4), 32, Math.max(40, l - 6)), d * 11 + 0.2 * w]),
    am: (b, w, d, l) => (wide(b, w) ? [90, -Math.sign(w) * 1.5] : [cl(l - 9, b + 5, 90), 0.45 * w]),
    wg: (b, w, d, l) => (w * d > 0 ? [cl(l - 2.5, b + 4, 97), d * 28] : wide(b, w) ? [96.5, d * 5.5] : [cl(l - 2, b + 2, 96), d * 19]),
    wm: (b, w, d, l) => (w * d > 0 ? [cl(l - 5, b + 4, 96), d * 27] : wide(b, w) ? [95, d * 7] : [cl(l - 6, b, 92), d * 17]),
    st: (b, w, d, l, low) => (wide(b, w) ? [96, Math.sign(w) * 2] : [l - (low ? 9 : 1), d * 6 + (low ? 0.5 : 0.22) * w]),
    s2: (b, w, d, l) => (wide(b, w) ? [91, -Math.sign(w) * 3] : [cl(l - 8, b + 4, 92), d * 6 + 0.4 * w])
  };
  const back = b => (b < 22 ? cl(b * 0.52, 4.5, 12) : cl(0.62 * b - 2.2, 11, 41)); // how far out the last line stands
  const DEFEND = {
    cb: (b, w, d) => [back(b), d * 4.8 + (b < 30 ? 0.3 : 0.5) * w],
    fb: (b, w, d) => [back(b) + (w * d > 0 ? 1.4 : 0.6), d * 14 + (b < 30 ? 0.36 : 0.48) * w],
    dm: (b, w) => [back(b) + 8.5, 0.5 * w],
    hm: (b, w, d) => [back(b) + 10, d * 5.5 + 0.48 * w],
    cm: (b, w, d) => [back(b) + 11, d * 9.5 + 0.46 * w],
    am: (b, w) => [back(b) + 19, 0.5 * w],
    wg: (b, w, d) => [back(b) + 13.5, d * 18 + 0.42 * w],
    wm: (b, w, d) => [back(b) + 11, d * 16 + 0.45 * w],
    st: (b, w, d) => [Math.min(back(b) + 28, b + 4), d * 4 + 0.5 * w],
    s2: (b, w, d) => [Math.min(back(b) + 23, b + 1), d * 5 + 0.5 * w]
  };

  // ---- the ball on grass: it loses .6 m/s a second and 18 % of its speed. The two questions a passer asks: how long will it take, and how hard must I hit it
  const C0 = 0.6,
    C1 = 0.18;
  function rollTime(v, D) {
    let t = (D / v) * 1.15;
    for (let i = 0; i < 6; i++) {
      const e = Math.exp(-C1 * t),
        x = ((v + C0 / C1) * (1 - e)) / C1 - (C0 / C1) * t,
        s = (v + C0 / C1) * e - C0 / C1;
      if (s < 0.3) return 9;
      t += (D - x) / s;
    }
    return t > 0 && t < 9 ? t : 9;
  }
  function rollSpeed(D, end) {
    let v = end + (2.1 * D) / (end + 6);
    for (let i = 0; i < 6; i++) {
      const f = (v - end) / C1 - (C0 / (C1 * C1)) * Math.log((C0 + C1 * v) / (C0 + C1 * end)) - D;
      v -= (f * (C0 + C1 * v)) / v;
    }
    return v;
  }
  // how long a man needs from standing (measured on our recorded men), and from the way he is moving now
  const HI = 0.22,
    SC = 22,
    F0 = 4,
    F1 = 18,
    F2 = 0.8; // how much a high ball is worth, how steeply the pitch gains in worth, and how the flow of the attacks grows
  const T0 = d => (d < 5 ? Math.sqrt(d / 2.2) : 1.508 + (d - 5) / 7.5);
  function eta(p, x, z, slack) {
    const M = p.M,
      dx = x - M.x,
      dz = z - M.z,
      D = H(dx, dz),
      d = D - slack;
    return d <= 0 ? 0 : Math.max(0.04, T0(d) - ((0.18 * (M.vx * dx + M.vz * dz)) / D) * Math.min(1, d / 1.5));
  }

  function create(o) {
    const on = o.on || {},
      fouls = (o.fouls || [9, 9]).slice(),
      G = {
        P: [[], []],
        B: {x: 0, y: R, z: 0, vx: 0, vy: 0, vz: 0, st: 'dead', p: null, to: null, by: null, byT: 0, tt: 0},
        own: 0,
        clock: 0,
        half: 1,
        mode: 'stop',
        sc: [0, 0],
        ev: o.events,
        fade: 0,
        view: 'tv',
        done: false,
        time: 0,
        nets: [null, null],
        snap: true,
        bx: 0,
        bz: 0,
        push: [0, 0],
        count: {pass: 0, passOk: 0, shot: 0, tackle: 0, cut: 0, throwin: 0, goalkick: 0, foul: 0, turn: 0, play: 0, own0: 0, own1: 0}
      };
    const P = G.P,
      B = G.B,
      N = G.count,
      A = s => (s ? -1 : 1) * (G.half == 1 ? 1 : -1),
      K = n => DB.list.find(e => e.n == n);
    for (const s of [0, 1]) {
      const f = pick(['4-3-3', '4-3-3', '4-2-3-1', '4-4-2']);
      LINEUP[f].forEach((r, i) =>
        P[s].push({
          s,
          i,
          num: NUM[i],
          role: r.slice(0, 2),
          side: r[2] == '+' ? 1 : r[2] == '-' ? -1 : 0,
          M: new Mover({x: 0, z: 0}),
          ph: rn(0, 9),
          left: i == 4 || i == 10 || Math.random() < 0.15,
          top: rn(7.2, 8.2) + ({wg: 0.3, st: 0.2, cb: -0.3, dm: -0.3}[r.slice(0, 2)] || 0),
          still: true,
          job: null,
          run: null,
          att: !s,
          sees: 0,
          look: 0,
          got: 0,
          out: 0,
          aim: null,
          aimT: 0
        })
      );
    }
    G.ref = {M: new Mover({x: -6, z: -8}), ref: true, still: true, job: null, ph: 0, top: 6};
    G.all = [...P[0], ...P[1], G.ref];
    for (const p of G.all) p.M.look = B;
    let men = [P[0].slice(), P[1].slice()]; // the men still on the pitch
    const all = () => men[0].concat(men[1]),
      dist = (p, x, z) => H(p.M.x - x, p.M.z - z),
      closest = (L_, x, z) => {
        let b = null,
          c = 1e9;
        for (const p of L_) {
          const e = dist(p, x, z);
          if (e < c) {
            c = e;
            b = p;
          }
        }
        return b;
      };
    const near = (s, x, z, no) =>
      closest(
        men[s].filter(p => p.i && p !== no && !p.M.act),
        x,
        z
      ) || men[s].find(p => p.i && p !== no);
    const local = (s, x, z) => [x * A(s) + L, z * A(s)],
      world = (s, u, w) => [(u - L) * A(s), w * A(s)];

    // ---- little scripts that run side by side: a kick, a header, a corner
    const TK = [],
      run = g => {
        TK.push({g, w: 0});
      },
      until = (f, mx) => {
        const e = G.time + (mx || 4);
        return () => f() || G.time > e;
      };
    function scripts(dt) {
      for (const t of TK.slice()) {
        if (!TK.includes(t)) continue;
        if (typeof t.w == 'number') {
          t.w -= dt;
          if (t.w > 0) continue;
        } else if (t.w && !t.w()) continue;
        const r = t.g.next();
        if (!r.done) t.w = r.value || 0;
        else if (TK.includes(t)) TK.splice(TK.indexOf(t), 1);
      }
    }

    // ================================================================ the director
    // Every event of the match is on the list G.ev. Goals and cards must be seen; shots, corners and offsides come up by themselves, but never more of them than the list holds
    const MUST = ['goal', 'card', 'red'],
      next = (s, ...k) => G.ev.find(e => !e.done && e.s == s && k.includes(e.k)),
      late = e => (e ? G.clock - e.m : -99),
      must = () => G.ev.filter(e => !e.done && MUST.includes(e.k)).length;
    function direct() {
      const w = [0, 1].map(s => cl((late(next(s, 'goal')) + 10) / 6, 0, 1)); // only a goal gets help. The other shots come by themselves
      if (w[0] && w[1]) {
        const a = late(next(0, 'goal')),
          b = late(next(1, 'goal')),
          k = Math.abs(a - b) > 3 ? (a > b ? 0 : 1) : G.own;
        w[1 - k] = 0;
      } // both due: one after the other
      const flow = cl((G.time - (G.shotT || 0) - F0) / F1, 0, F2);
      if (!w[1 - G.own]) w[G.own] = Math.max(w[G.own], flow); // the longer no shot has come, the more an attack flows
      const sh = N.own0 + N.own1 > 8 ? N.own0 / (N.own0 + N.own1) - (o.share || 0.5) : 0; // who has had the ball too much
      G.push = [w[0], w[1]];
      G.lean = cl(sh * 3, -0.4, 0.4);
    }
    const edge = s => cl(G.push[s] - G.push[1 - s] + (s ? 1 : -1) * G.lean, -1, 1); // -1 to 1: how much help this side gets just now
    // how good is a shot from here? About the share of such shots that goes in
    function chance(x, z, a) {
      const d = L - x * a,
        g = H(d, z);
      if (d < 0.5) return 0;
      return at(7.32 * d, Math.max(1, d * d + z * z - 13.4)) * 0.55 * Math.exp(-g / 22);
    }
    function blockers(x, z, s, X, Z) {
      let n = 0;
      const dx = X - x,
        dz = Z - z,
        D = H(dx, dz) || 1;
      for (const f of men[1 - s]) {
        if (!f.i) continue;
        const u = ((f.M.x - x) * dx + (f.M.z - z) * dz) / (D * D);
        if (u > 0.04 && u < 0.95 && H(x + dx * u - f.M.x, z + dz * u - f.M.z) < 1.1) n++;
      }
      return n;
    }
    // may he shoot, and how will it end? One of the endings on the list, or none
    function ending(s, c, d) {
      const g = next(s, 'goal'),
        l = late(g),
        dry = G.time - (G.shotT || 0);
      if ((d > 25 && Math.random() > 0.01) || (g && l > -3 && dry < 35 && ((d > 21 && l < 14) || (d > 17.5 && l < 7)))) return null; // nobody shoots from forty metres
      if (g && ((l > -5 && c > cl(0.12 - l * 0.012, 0.035, 0.15)) || (l > -14 && c > 0.26))) return g;
      if (l > -3 && dry < 35 && Math.random() < 0.85) return null; // a goal is due: he waits for a better moment
      if (G.time - (G.shotT || -99) < 5 || Math.random() > (c > 0.055 ? 1 : c > 0.035 ? 0.3 : c > 0.02 ? 0.08 : 0) * (d > 18 ? 0.55 : 1)) return null; // from far out he only tries now and then
      const a = next(s, 'save'),
        b = next(s, 'wide');
      return a && (!b || Math.random() < 0.28 + c) ? a : b || null;
    }
    function note(e) {
      if (e.done) return;
      e.done = true;
      e.m = cl(G.clock, 0.1, 90);
      if (e.k == 'goal') G.sc[e.s]++;
      if (on.note) on.note(e, G);
    }

    // ================================================================ who goes where
    // the line behind which a team-mate would be offside, in metres from our own goal line
    function offLine(s) {
      const a = A(s);
      let x = -99,
        y = -99;
      for (const f of men[1 - s]) {
        const u = f.M.x * a;
        if (u > x) {
          y = x;
          x = u;
        } else if (u > y) y = u;
      }
      return Math.max(y, B.x * a, 0) + L;
    }
    function spot(p) {
      const s = p.s,
        [b, w] = local(s, G.bx, G.bz),
        sway = [Math.cos(G.time * 0.23 + p.ph * 2) * 0.9, Math.sin(G.time * 0.29 + p.ph) * 0.9];
      if (!p.i) {
        // the keeper: on the line from the ball to the goal, further out the further away the ball is
        const [bu, bz] = local(s, B.x, B.z),
          g = H(bu, bz) || 1,
          out = p.att && B.st != 'free' ? cl(bu * 0.24, 3, 17) : bu < 34 ? cl(g * 0.13, 0.9, 4) : cl(g * 0.15, 3, 13);
        return world(s, Math.max(0.8, (bu / g) * out), cl((bz / g) * out, -5, 5));
      }
      let u, v;
      if (p.att) {
        const l = offLine(s);
        if (G.time > (p.lowT || 0)) {
          p.lowT = G.time + rn(3, 6);
          p.low = Math.random() < 0.3;
        }
        [u, v] = ATTACK[p.role](b, w, p.side, l, p.low);
        u = Math.min(u, l - 0.7);
        if (G.mode == 'play' && G.time > p.aimT) {
          p.aimT = G.time + rn(0.6, 1.1);
          p.aim = pocket(p, u, v);
        }
        if (p.aim && G.mode == 'play') {
          u += p.aim[0];
          v += p.aim[1];
        }
      } else {
        [u, v] = DEFEND[p.role](b, w, p.side);
        const q = p.mark;
        if (q) {
          // goal side of his man, tighter the nearer our goal is
          const [mu, mv] = local(s, q.M.x, q.M.z),
            g = H(mu, mv) || 1,
            gap = cl(mu * 0.05, 0.9, 3) * (1 + G.push[1 - s]),
            tu = mu - (mu / g) * gap,
            tv = mv - (mv / g) * gap * 0.9,
            k = cl(1.25 - mu / 62, 0.25, 0.95) * cl(1.5 - H(tu - u, tv - v) / 13, 0, 1) * (1 - 0.3 * G.push[1 - s]);
          u += (tu - u) * k;
          v += (tv - v) * k;
        }
      }
      return world(s, cl(u + sway[0], 1.5, 101), cl(v + sway[1], -32, 32));
    }
    // around his place: where is he free, with an open way for the ball?
    function pocket(p, u, v) {
      const s = p.s,
        now = p.aim || [0, 0],
        [bu, bw] = local(s, B.x, B.z),
        F = men[1 - s].map(f => local(s, f.M.x, f.M.z)),
        M_ = men[s].filter(q => q !== p).map(q => local(s, q.M.x, q.M.z)),
        far = p.role == 'cb' ? 3.5 : 6.5,
        off = offLine(s) - 0.5,
        turn = rn(0, 1);
      let best = now,
        top = -9;
      for (let k = -1; k < 8; k++) {
        const r = k < 0 ? 0 : far * (k % 2 ? 1 : 0.6),
          g = ((k + turn) * PI) / 4,
          dx = Math.cos(g) * r,
          dz = Math.sin(g) * r,
          x = Math.min(u + dx, off),
          z = cl(v + dz, -32, 32),
          lx = x - bu,
          lz = z - bw,
          D = H(lx, lz) || 1;
        let lane = 9,
          open = 9,
          mate = 9;
        for (const [fx, fz] of F) {
          const q = cl(((fx - bu) * lx + (fz - bw) * lz) / (D * D), 0, 1);
          if (q > 0.08) lane = Math.min(lane, H(bu + lx * q - fx, bw + lz * q - fz));
          open = Math.min(open, H(x - fx, z - fz));
        }
        for (const [fx, fz] of M_) mate = Math.min(mate, H(x - fx, z - fz));
        const c = Math.min(lane, 3) / 3 + (Math.min(open, 7) / 7) * 0.9 - (Math.max(0, 8 - mate) / 8) * 1.1 - H(dx - now[0], dz - now[1]) / 14 - Math.abs(D - 15) * 0.012;
        if (c > top) {
          top = c;
          best = [x - u, z - v];
        }
      }
      return best;
    }

    // ================================================================ ten times a second: who has seen what, who goes for the ball, who marks whom, who runs
    let beat = 0;
    function sense() {
      for (const p of all()) {
        const v = G.own == p.s;
        if (p.att == v) p.sees = 0;
        else if (!p.sees) p.sees = G.time + (p.i ? rn(0.15, 0.6) + (v ? 0 : 0.5 * G.push[1 - p.s]) : 0.1);
        else if (G.time > p.sees) {
          p.att = v;
          p.sees = 0;
          p.run = null;
          p.aim = null;
        }
      }
      if (beat++ % 3 == 0) direct();
      if (G.mode != 'play') return;
      if (B.st == 'free') chase();
      else G.go = [null, null];
      const d = 1 - G.own,
        a = A(d),
        D = men[d],
        O = men[G.own],
        bu = B.x * a + L;
      // marking: their most dangerous man first, the nearest free defender takes him
      D.forEach(p => {
        p.mark = null;
      });
      const T = O.filter(q => q.i && q !== B.p).sort((p, q) => (p.M.x - q.M.x) * a),
        free = D.filter(p => p.i && p !== G.press && !['st', 's2'].includes(p.role));
      for (const q of T) {
        let b = null,
          c = 12;
        for (const p of free) {
          if (p.mark) continue;
          const [x, z] = p.place || [p.M.x, p.M.z],
            e = H(x - q.M.x, z - q.M.z) * 0.6 + H(p.M.x - q.M.x, p.M.z - q.M.z) * 0.4;
          if (e < c) {
            c = e;
            b = p;
          }
        }
        if (b) b.mark = q;
      }
      // pressing: one man goes to the ball, a second covers behind him. High up they only shut the way
      if (B.p && B.st != 'hand' && B.p.s != d) {
        const L_ = D.filter(p => p.i && !p.M.act && G.time > p.out),
          t = p => eta(p, B.x, B.z, 1) - (p === G.press ? 0.4 : 0) + (p.M.x * a > B.x * a + 1 ? 0.45 : 0);
        L_.sort((p, q) => t(p) - t(q));
        G.press = L_[0] || null;
        G.cover = L_.slice(1).find(p => dist(p, B.x, B.z) < 16 && p.role != 'cb') || null;
        G.hard = bu < 80 || G.push[d] > 0.2 || G.time - (G.lostT || 0) < 3.5;
      } else G.press = G.cover = null;
      if (B.p && B.p.i && B.st == 'feet') runs(G.own);
      tackles();
    }
    // a run: behind the last line, past the man on the wing, or into the box
    function runs(s) {
      const p = B.p,
        line = offLine(s),
        [bu] = local(s, B.x, B.z),
        calm = dist(closest(men[1 - s], B.x, B.z), B.x, B.z) > 2.4;
      for (const q of men[s]) {
        if (!q.i || q === p || q.run || q.M.act || q.job) continue;
        const [u, w] = local(s, q.M.x, q.M.z);
        if (
          ['st', 'wg', 'wm', 's2', 'am', 'cm'].includes(q.role) &&
          calm &&
          line - u < 11 &&
          line < 97 &&
          line - bu < 40 &&
          bu > 30 &&
          Math.random() < 0.035 + 0.06 * G.push[s]
        ) {
          const deep = line > 86,
            t = Math.sign(w || 1) * Math.max(0, Math.abs(w) - rn(4, deep ? 9 : 12)),
            [x, z] = world(s, Math.min(line + (deep ? rn(4, 7) : rn(7, 12)), 99), t);
          const e = next(s, 'offside');
          q.run = {x, z, t: G.time + rn(1.6, 2.4), deep: true, early: e && G.time - (G.flagT || 0) > 40 && Math.random() < 0.3 ? e : null};
          return;
        }
        if (q.role == 'fb' && ['wg', 'wm'].includes(p.role) && p.side == q.side && bu > 50 && u > bu - 16 && u < bu + 3 && Math.random() < 0.05) {
          const [x, z] = world(s, Math.min(bu + 14, 98), q.side * 30.5);
          q.run = {x, z, t: G.time + 2.6};
          return;
        }
      }
    }
    // who can be at the ball first? The way it will take is worked out ahead, every man looks for the first point he can reach in time
    function foresee() {
      const b = {x: B.x, y: B.y, z: B.z, vx: B.vx, vy: B.vy, vz: B.vz, ax: B.ax || 0, az: B.az || 0, net: null},
        T = [];
      for (let i = 0; i < 48; i++) {
        T.push([b.x, b.y, b.z]);
        for (let k = 0; k < 4; k++) roll(b, 0.02);
      }
      G.path = T;
      G.pathT = G.time;
      G.stale = false;
    }
    function arrive(p, high) {
      const T = G.path,
        t0 = G.time - G.pathT;
      for (let i = Math.max(0, Math.ceil(t0 / 0.08)); i < T.length; i++) {
        const [x, y, z] = T[i];
        if (y > (high ? 2.15 : 0.75) || Math.abs(x) > L + 0.5 || Math.abs(z) > W + 0.4) continue;
        const l = i * 0.08 - t0;
        if (eta(p, x, z, 0.55) + (p === B.to ? 0 : 0.15) <= l + 0.04) return {x, y, z, t: G.time + l};
      }
      const [x, y, z] = T[T.length - 1];
      return {x: cl(x, -L, L), y, z: cl(z, -W, W), t: G.time + Math.max(4, eta(p, x, z, 0.5)), no: true};
    }
    function chase() {
      if (G.stale || !G.path || G.time - G.pathT > 3) foresee();
      const first = [null, null];
      for (const s of [0, 1]) {
        let c = 1e9;
        for (const p of men[s]) {
          if (p.M.act || G.time < p.out || (p === B.by && G.time < B.byT + 0.5) || (B.by && p.s != B.by.s && G.time < B.byT + 0.24 + 0.2 * G.push[B.by.s])) continue;
          if (!p.i && !(local(s, B.x, B.z)[0] < 38)) continue;
          const m = arrive(p, false);
          if (!p.i && (local(s, m.x, m.z)[0] > 15 || Math.abs(m.z) > 19)) continue;
          const t = m.t - (p === B.to ? 0.7 : 0) - (p === (G.go || [])[s] ? 0.15 : 0);
          if (t < c) {
            c = t;
            first[s] = p;
            p.meet = m;
          }
        }
      }
      // the receiver meets the ball where it was meant to come, unless somebody is about to get there before him
      const q = B.to;
      if (q && first[q.s] === q && B.aim && !q.meet.no) {
        const f = first[1 - q.s];
        if (!f || f.meet.t > q.meet.t + 0.5) {
          const T = G.path,
            t0 = G.time - G.pathT;
          let b = q.meet,
            c = 1e9;
          for (let i = Math.ceil(t0 / 0.08); i < T.length; i++) {
            const l = i * 0.08 - t0;
            if (l < q.meet.t - G.time || T[i][1] > 0.75) continue;
            const e = H(T[i][0] - B.aim[0], T[i][2] - B.aim[1]);
            if (e < c) {
              c = e;
              b = {x: T[i][0], y: T[i][1], z: T[i][2], t: G.time + l};
            }
          }
          q.meet = b;
        }
      }
      G.go = first;
    }

    // ================================================================ moving
    // go there at this speed. Nobody starts, stops or turns at once: the wish may only differ from the present speed by so much
    function go(p, x, z, v, face, tight) {
      const M = p.M,
        X = x - M.x,
        Z = z - M.z,
        d = H(X, Z);
      let dx = 0,
        dz = 0;
      if (p.still) {
        if (d < (tight ? 0.3 : 1.6)) v = 0;
        else p.still = false;
      } else if (d < (tight ? 0.12 : 0.45)) {
        p.still = true;
        v = 0;
      }
      if (v > 0) {
        v = Math.min(v, tight == 2 ? 99 : Math.sqrt(2 * 3.6 * Math.max(0.02, d - 0.05)));
        dx = (X / d) * v;
        dz = (Z / d) * v;
      }
      if (tight != 2)
        for (const q of all()) {
          if (q === p) continue;
          const ex = M.x - q.M.x,
            ez = M.z - q.M.z,
            e = H(ex, ez),
            r = q.s == p.s ? 2.4 : 1.1;
          if (e < r && e > 0.01) {
            const k = ((r - e) / r) * 1.6;
            if (v > 0 || k > 0.6) {
              dx += (ex / e) * k;
              dz += (ez / e) * k;
            }
          }
        }
      wish(p, dx, dz, face, tight == 2 ? (dx * M.vx + dz * M.vz < M.vx * M.vx + M.vz * M.vz ? 2.5 : 2.1 - H(M.vx, M.vz) * 0.08) : 0);
    }
    function wish(p, dx, dz, face, lim) {
      const M = p.M,
        ex = dx - M.vx,
        ez = dz - M.vz,
        e = H(ex, ez),
        sp = H(M.vx, M.vz),
        l = lim || (ex * M.vx + ez * M.vz < 0 ? 1.5 : 1.2 - sp * 0.04);
      if (e > l) {
        dx = M.vx + (ex / e) * l;
        dz = M.vz + (ez / e) * l;
      }
      const s = H(dx, dz);
      if (face == null) face = s > 2 ? at(dx, dz) : at(B.x - M.x, B.z - M.z);
      M.want(dx, dz, face);
    }
    const eye = p => at(B.x - p.M.x, B.z - p.M.z);
    function think() {
      const free = B.st == 'free',
        play = G.mode == 'play';
      for (const p of all()) {
        const M = p.M;
        if (M.act) continue;
        M.low = p.i ? p === G.press && dist(p, B.x, B.z) < 4 : G.own != p.s && play && local(p.s, B.x, B.z)[0] < 34;
        if (p.job) {
          const j = p.job,
            d = dist(p, j.x, j.z);
          let v = j.v || 4.5;
          if (j.T) {
            const l = j.T - G.time;
            v = l > 0.05 ? cl((d / l) * 1.08, 0, 8) : 6;
          }
          go(p, j.x, j.z, v, j.face != null ? j.face : d < 2 && !j.fast ? eye(p) : null, j.T ? 2 : 1);
          continue;
        }
        if (p === B.p && B.st != 'free') {
          if (play && !p.busy) onBall(p);
          const C = p.C || {d: M.yaw, v: 0};
          wish(p, Math.sin(C.d) * C.v, Math.cos(C.d) * C.v, C.v > 0.6 ? C.d : null, C.sharp ? 2.5 : 2);
          continue;
        }
        if (play && free && G.go && G.go[p.s] === p && p.meet) {
          const m = p.meet,
            d = dist(p, m.x, m.z),
            l = m.t - G.time,
            rival = G.go[1 - p.s];
          if (p === B.to || !B.to || (p.s != B.to.s && rival && m.t < rival.meet.t + 0.3) || p.s == G.own) {
            go(p, m.x, m.z, l > 0.12 ? cl((d / l) * 1.12, d > 0.5 ? 1.4 : 0, p.top) : p.top, d < 2.2 ? eye(p) : null, 2);
            continue;
          }
          const q = B.to,
            g = local(p.s, q.meet ? q.meet.x : q.M.x, q.meet ? q.meet.z : q.M.z),
            k = H(g[0], g[1]) || 1,
            [x, z] = world(p.s, g[0] - (g[0] / k) * 1.5, g[1] - (g[1] / k) * 1.5),
            e = dist(p, x, z);
          go(p, x, z, cl(e * 1.1, 1.5, G.hard === false ? 5 : p.top), null, e > 1 ? 2 : 0);
          continue;
        } // too late for the ball: he closes the receiver down
        if (play && p === G.press && B.p) {
          shut(p);
          continue;
        }
        if (play && p === G.cover && B.p && G.hard) {
          const g = local(p.s, B.x, B.z),
            k = H(g[0], g[1]) || 1,
            [x, z] = world(p.s, g[0] - (g[0] / k) * 6, g[1] * 0.92 - (g[1] / k) * 6);
          const d = dist(p, x, z);
          go(p, x, z, d > 9 ? 5.8 : d > 4 ? 4.4 : 2.4, d < 5 ? eye(p) : null, d > 4 ? 2 : 0);
          continue;
        }
        if (p.run) {
          if (G.time > p.run.t || !p.att) p.run = null;
          else {
            const off = offLine(p.s) - 0.6,
              u = local(p.s, M.x, M.z)[0];
            let {x, z} = p.run;
            if (p.run.deep && !p.run.early && B.to !== p && u > off - 1.2) {
              const v = world(p.s, off, local(p.s, x, z)[1]);
              x = v[0];
              z = M.z + cl(z - M.z, -4, 4);
            }
            go(p, x, z, p.run.deep && B.to !== p ? 5.8 : p.top, null, 2);
            continue;
          }
        }
        const [x, z] = (p.place = spot(p)),
          d = dist(p, x, z),
          swift = play && G.time - (G.lostT || -9) < 4.5,
          goalward = (x - M.x) * A(p.s) < 0;
        let v = !play ? (d > 14 ? 3.6 : d > 5 ? 2.2 : 1.4) : d > 18 ? 5.6 : d > 11 ? 4.2 : d > 6.5 ? 2.9 : d > 3 ? 1.7 : 1.1;
        if (swift && d > 7) v = Math.min(p.top, v + 1.4);
        if (play && p.i && p.att && !goalward && d > 3) {
          const u = local(p.s, G.bx, 0)[0];
          if (u > 44 && !['cb', 'dm'].includes(p.role)) v = Math.min(p.top, v + cl((u - 44) / 18, 0, 1) * (1.6 + G.push[p.s]));
        } // the attack goes on: up with it
        if (play && !p.att && p.i) v *= 1 - 0.2 * G.push[1 - p.s];
        if (!p.att && p.mark && local(p.s, p.mark.M.x, 0)[0] < 34 && d > 0.9) v = Math.max(v, Math.min(p.top, d * 2.1));
        if (!p.i) v = play ? Math.min(5.5, Math.max(v, d * 2)) : v;
        go(p, x, z, v, v < 3.1 && ((!p.att && goalward) || d < 5) ? eye(p) : null);
      }
      const r = G.ref,
        M = r.M;
      if (M.act) return;
      if (r.job) return go(r, r.job.x, r.job.z, r.job.v || 5, r.job.face);
      let x = G.bx * 0.82 - Math.sign(G.bx || 1) * 4,
        z = G.bz * 0.45 - 10;
      const ex = x - B.x,
        ez = z - B.z,
        e = H(ex, ez) || 1;
      if (e < 11) {
        x += (ex / e) * (11 - e);
        z += (ez / e) * (11 - e);
      } // never nearer than eleven metres to the ball
      const d = H(x - M.x, z - M.z),
        close = dist(r, B.x, B.z) < 7;
      go(r, x, z, close ? 5.5 : d > 12 ? 5 : d > 6 ? 3.4 : 1.7, null, close ? 2 : 0);
    }
    // the man who presses: quick to come, then he stays goal side at arm's length and waits for his moment
    function shut(p) {
      const q = B.p.M,
        g = local(p.s, B.x, B.z),
        k = H(g[0], g[1]) || 1,
        gap = G.hard ? cl(1.15 + H(q.vx, q.vz) * 0.12, 1.1, 1.9) : 3.6,
        [x, z] = world(p.s, g[0] - (g[0] / k) * gap, g[1] - (g[1] / k) * gap),
        M = p.M,
        d = dist(p, x, z);
      if (d > 4.5) return go(p, x + q.vx * 0.35, z + q.vz * 0.35, G.hard ? cl(d * 0.95, 4.6, p.top) : cl(d * 0.5, 1.8, 4.2), null, G.hard ? 2 : 0);
      let X = q.vx * 0.92 + (x - M.x) * 1.7,
        Z = q.vz * 0.92 + (z - M.z) * 1.7;
      const v = H(X, Z),
        m = p.top * 0.95;
      if (v > m) {
        X *= m / v;
        Z *= m / v;
      }
      wish(p, X, Z, eye(p), 2.4);
    }

    // two bodies cannot be in one place: whoever gets too close is eased away
    function apart(dt) {
      const A = G.all,
        k = Math.min(1, dt * 9);
      for (let i = 0; i < A.length; i++) {
        const a = A[i];
        if (a.off) continue;
        for (let j = i + 1; j < A.length; j++) {
          const b = A[j];
          if (b.off) continue;
          const dx = a.M.x - b.M.x,
            dz = a.M.z - b.M.z;
          if (dx > 0.62 || dx < -0.62 || dz > 0.62 || dz < -0.62) continue;
          const d = H(dx, dz);
          if (d >= 0.62) continue;
          const m = (0.62 - d) * 0.5 * k,
            x = d > 0.01 ? dx / d : 1,
            z = d > 0.01 ? dz / d : 0,
            fa = a.M.act && a.M.act.e.k != 'kick' ? 0 : 1,
            fb = b.M.act && b.M.act.e.k != 'kick' ? 0 : 1;
          if (fa) {
            a.M.x += x * m;
            a.M.sx += x * m;
            a.M.z += z * m;
            a.M.sz += z * m;
          }
          if (fb) {
            b.M.x -= x * m;
            b.M.sx -= x * m;
            b.M.z -= z * m;
            b.M.sz -= z * m;
          }
        }
      }
    }

    // ================================================================ the man on the ball
    // how much is the ball worth at this place? It grows by half every ten metres, and steeply in front of their goal
    const worth = (s, x, z) => {
        const [u, w] = local(s, x, z),
          g = H(105 - u, w);
        return 0.1 * Math.exp((u - 105) / SC) + (g < 45 ? 0.6 * Math.exp(-g / 11) * cl(1.25 - (Math.abs(w) / Math.max(6, 111 - u)) * 0.55, 0.35, 1) : 0);
      },
      room_ = m => 0.5 + (0.5 * Math.min(m, 5)) / 5;
    // every pass he could play now: to the feet, into the path, over the top
    function passes(p) {
      const s = p.s,
        a = A(s),
        F = men[1 - s].filter(f => !f.M.act || f.M.act.e.k != 'fall'),
        line = offLine(s) - L,
        out = [],
        help = edge(s),
        face = p.M.yaw,
        bored = cl((G.time - (G.since || 0) - 8) / 14, 0, 1) * (G.push[1 - s] > 0.3 ? 1 : 0.8);
      for (const q of men[s]) {
        if (q === p || q.M.act || q.job || (!q.i && local(s, B.x, B.z)[0] > 45)) continue;
        const M = q.M,
          qu = M.x * a,
          early = q.run && q.run.early;
        if (qu > line + 0.15 && qu > 0 && !(early && qu < line + 3)) continue; // he stands offside
        const D0 = dist(q, B.x, B.z),
          t0 = D0 / 13 + 0.3,
          W_ = [[M.x + M.vx * t0 * 0.75, M.z + M.vz * t0 * 0.75]];
        if (q.i) {
          if (q.run) W_.push([M.x + (q.run.x - M.x) * 0.55, M.z + (q.run.z - M.z) * 0.55], [M.x + (q.run.x - M.x) * 0.85, M.z + (q.run.z - M.z) * 0.85]);
          W_.push([M.x + a * 5 + M.vx * 0.3, M.z * 0.96 + M.vz * 0.3]);
          if (line - qu < 8 && qu > -12) W_.push([a * Math.min(line + 8, 46), M.z * 0.75]);
        }
        W_.forEach(([X, Z], n) => {
          if (Math.abs(X) > 50 || Math.abs(Z) > 32.6) return;
          const D = H(X - B.x, Z - B.z);
          if (D < 5.5 || D > 48) return;
          const turn = Math.abs(wrap(at(X - B.x, Z - B.z) - face));
          for (const high of D > 21 && (n || Math.abs(M.z - B.z) > 18 || D > 28) ? [0, 1] : [0]) {
            let t,
              v = 0;
            if (high) t = Math.sqrt(D * 0.128) + 0.1;
            else {
              v = cl(rollSpeed(D, n ? 3.6 : cl(4 + D * 0.13, 5, 8)), 7, 20);
              t = rollTime(v, D);
              if (t > 3.4) continue;
            }
            const tq = eta(q, X, Z, 0.5);
            if (tq > t + 0.55) continue;
            let ok = sig((t + 0.4 - tq) / 0.14);
            for (const f of F) {
              // can one of them get to its path in time?
              if (high) {
                const m = eta(f, X, Z, 1.2) + 0.3 - t;
                ok *= 1 - 0.75 * sig(-(m + 0.15 * help) / 0.25);
                continue;
              }
              let e = 0;
              for (let u = 0.16; u < 0.9; u += 0.13)
                e = Math.max(e, sig(-(eta(f, B.x + (X - B.x) * u, B.z + (Z - B.z) * u, f.i ? 0.7 : 1.2) + 0.24 + 0.1 * help - t * u) / 0.15));
              // at the end of the way: into space the first one there has it; to his feet a marker behind him can only get in front now and then
              e = Math.max(e, n ? sig((tq - eta(f, X, Z, 0.5) - 0.05 - 0.1 * help) / 0.18) : 0.3 * sig(-(eta(f, X, Z, 0.4) + 0.12 + 0.1 * help - t) / 0.2));
              ok *= 1 - e;
              if (ok < 0.12) break;
            }
            if (ok < 0.12) continue;
            let open = 9;
            for (const f of F) open = Math.min(open, H(f.M.x + f.M.vx * t * 0.5 - X, f.M.z + f.M.vz * t * 0.5 - Z));
            const there = worth(s, X, Z),
              lose = 0.002 + 0.4 * worth(1 - s, X, Z);
            out.push({
              q,
              X,
              Z,
              v,
              t,
              high,
              ok,
              n,
              val:
                (ok *
                  there *
                  room_(open) *
                  (1 - 0.05 * turn) *
                  (high ? HI * (open < 3 ? 0.7 : 1) : 1) *
                  (q === p.from ? 0.88 : 1) *
                  (q.i ? 1 : 0.7) *
                  (1 - bored * cl((8 - (X - B.x) * a) / 16, 0, 0.7)) -
                  (1 - ok) * lose) *
                rn(0.93, 1.07)
            });
          }
        });
      }
      return out.sort((x, y) => y.val - x.val);
    }
    // which way to take the ball: free grass, towards their goal, no sharper a turn than needed
    function dribble(p) {
      const s = p.s,
        a = A(s),
        M = p.M,
        F = men[1 - s],
        head = H(M.vx, M.vz) > 1 ? at(M.vx, M.vz) : M.yaw,
        here = worth(s, M.x, M.z),
        foe = closest(F, M.x, M.z),
        e = dist(foe, M.x, M.z);
      let b = null,
        top = -99;
      for (let k = -7; k <= 8; k++) {
        const g = (k * PI) / 8 + (a * PI) / 2,
          r = 5.5,
          x = M.x + Math.sin(g) * r,
          z = M.z + Math.cos(g) * r;
        if (Math.abs(x) > 50.5 || Math.abs(z) > 32.6) continue;
        let open = 9,
          way = 9;
        for (const f of F) {
          open = Math.min(open, H(f.M.x + f.M.vx * 0.5 - x, f.M.z + f.M.vz * 0.5 - z));
          way = Math.min(way, H(f.M.x + f.M.vx * 0.2 - M.x - Math.sin(g) * 2.4, f.M.z + f.M.vz * 0.2 - M.z - Math.cos(g) * 2.4));
        }
        const c =
          (Math.min(open, 6) / 6) * 0.55 +
          (Math.min(way, 3) / 3) * 0.9 +
          (worth(s, x, z) / here - 1) * 0.9 +
          Math.cos(g - (a * PI) / 2) * 0.22 -
          (Math.abs(wrap(g - head)) / PI) * (e < 3 ? 0.35 : 0.8);
        if (c > top) {
          top = c;
          b = {d: g, open, way};
        }
      }
      if (!b) return {d: at(-M.x, -M.z), v: 2};
      const [u] = local(s, M.x, M.z),
        space = Math.min(b.open, b.way * 2),
        v = e < 2.4 ? 4.2 : space > 6 && u > 42 ? 6 : space > 4.5 ? 4.4 : 3;
      return {d: b.d, v: u < 40 && e > 7 ? Math.min(v, rn(1.6, 3)) : v, sharp: e < 3, open: b.open};
    }
    function onBall(p) {
      const s = p.s,
        a = A(s),
        M = p.M,
        t = G.time;
      if (t < p.look) return;
      p.look = t + rn(0.1, 0.2);
      if (!p.i) return keep(p);
      const [u, w] = local(s, B.x, B.z),
        foe = closest(men[1 - s], M.x, M.z),
        e = dist(foe, M.x, M.z),
        held = t - p.got,
        hot = e < 1.8 ? 1 : e < 3.2 ? 0.5 : 0,
        push = G.push[s],
        T = dribble(p);
      // 1. a shot?
      if (u > 72 && Math.abs(wrap(at(a * L - B.x, -B.z) - M.yaw)) < 2) {
        const c = chance(B.x, B.z, a) * Math.pow(0.62, blockers(B.x, B.z, s, a * L, 0)),
          end = ending(s, c, H(a * L - B.x, B.z));
        if (end) return run(shot(p, end));
      }
      // 2. a cross?
      if (u > 84 && Math.abs(w) > 13 && held > 0.3 && (u > 95 || hot || held > 1.1)) {
        const inBox = men[s].filter(q => q !== p && q.i && local(s, q.M.x, 0)[0] > 85 && Math.abs(q.M.z) < 15);
        if (inBox.length && Math.random() < 0.5) return run(crossing(p, inBox));
      }
      // 3. a pass, if it is better than keeping the ball. The longer he has it and the closer they come, the less he waits
      const O = passes(p),
        best = O[0],
        keepIt =
          worth(s, B.x + Math.sin(T.d) * 4, B.z + Math.cos(T.d) * 4) * room_(T.open || 0) * (1 - hot * 0.22) * cl(1.08 - held * 0.2, 0.45, 1.05) * (1 - push * 0.1);
      if ((best && best.ok > 0.45 && best.val > keepIt) || (best && held > 3.2 + (e > 6 ? 1.5 : 0))) {
        const good = O.filter(x => x.val > best.val * 0.9 && x.ok > 0.4),
          x = pick(good.slice(0, 3)) || best;
        return run(give(p, x));
      }
      // 4. no way out near our own goal: away with it
      if (u < 24 && hot == 1 && (!best || best.ok < 0.4) && Math.random() < 0.4) return run(clearIt(p));
      p.C = T;
    }
    // the keeper has it in his hands or at his feet
    function keep(p) {
      if (G.time - p.got < (B.st == 'hand' ? 1.5 : 0.8)) {
        p.C = {d: (A(p.s) * PI) / 2, v: B.st == 'hand' ? 1.2 : 0.8};
        return;
      }
      const O = passes(p).filter(x => x.ok > 0.72 && !(x.high && x.t < 1.2)),
        x = O[0];
      if (x && Math.random() < 0.8) return run(give(p, x));
      run(punt(p));
    }

    // ================================================================ kicks
    // choose the recorded kick that needs the least turning, and bring boot and ball together
    function strike(p, yaw, tw, end, gain, hit) {
      const M = p.M,
        n = Math.round(tw * 30);
      let b = null;
      for (const e of DB.kind.kick)
        for (const mir of [0, 1]) {
          const f = e.hit - n;
          if (f < 0) continue;
          const sg = mir ? -1 : 1,
            c = carry(e, f, e.hit, mir, 0),
            t = wrap(yaw - sg * e.dir - M.yaw - c[2]),
            k = Math.abs(t) + (!!mir != p.left ? 0.3 : 0) + Math.random() * 0.3;
          if (!b || k < b.k) b = {e, mir, f, t, k, sg};
        }
      const c = carry(b.e, b.f, b.e.hit, b.mir, b.t),
        cs = Math.cos(M.yaw),
        sn = Math.sin(M.yaw),
        y = M.yaw + c[2],
        j = (b.e.a + b.f) * 3,
        ux = DB.r[j] * b.sg,
        uz = DB.r[j + 1],
        q = (1 - Math.exp(-9 * tw)) / 9,
        rx = M.x + c[0] * cs + c[1] * sn + (M.vx - (ux * cs + uz * sn)) * q,
        rz = M.z - c[0] * sn + c[1] * cs + (M.vz - (-ux * sn + uz * cs)) * q,
        bx = b.e.ball[0] * b.sg,
        bz = b.e.ball[1];
      M.play(b.e, {mir: b.mir, from: b.f, wd: b.t, wt: tw, hit: b.e.hit, hitf: hit, to: end ? Math.min(b.e.l, b.e.hit + end) : b.e.l, gain});
      return [rx + bx * Math.cos(y) + bz * Math.sin(y), rz - bx * Math.sin(y) + bz * Math.cos(y)];
    }
    // he turns towards where it shall go, swings, and the ball is off. fly(): what the ball does then. False if somebody took it off him first
    function* kick(p, X, Z, tw, end, gain, fly) {
      const M = p.M,
        mine = () => B.p === p && (B.st == 'feet' || B.st == 'glide');
      p.busy = true;
      let yaw = at(X - B.x, Z - B.z);
      const e = G.time + 0.6;
      while (Math.abs(wrap(yaw - M.yaw)) > 1.25 && G.time < e) {
        p.C = {d: M.yaw + cl(wrap(yaw - M.yaw), -1.3, 1.3), v: 1.9, sharp: true};
        yield 0;
        if (!mine()) {
          p.busy = false;
          return false;
        }
        yaw = at(X - B.x, Z - B.z);
      }
      if (M.act || !mine()) {
        p.busy = false;
        return false;
      }
      let hit = 0;
      const [x, z] = strike(p, yaw, tw, end, gain, () => {
          hit = 1;
          if (!mine()) return;
          B.x = x;
          B.z = z;
          hit = 2;
          off(p);
          fly();
          if (on.sound) on.sound(gain < 1 ? 'kick' : 'shot');
        }),
        d = H(x - B.x, z - B.z) || 1,
        w = Math.min(2.5, (d / tw) * 0.6);
      B.g = {a: [B.x, B.z], v: [B.vx, B.vz], b: [x, z], w: [((x - B.x) / d) * w, ((z - B.z) / d) * w], t: 0, d: tw};
      B.st = 'glide';
      yield () => hit || !M.act;
      p.busy = false;
      p.C = null;
      if (hit < 2 && B.p === p && B.st == 'glide') {
        B.st = 'feet';
        B.tt = 0;
      }
      return hit == 2;
    }
    function off(p) {
      for (const q of all()) q.ready = false;
      B.st = 'free';
      B.p = null;
      B.by = p;
      B.byT = G.time;
      B.to = null;
      B.aim = null;
      B.ax = B.az = 0;
      B.why = null;
      G.stale = true;
      p.got = 0;
    }
    // roll or throw it: leave the foot at this speed, or be there after so many seconds
    function send(X, Z, v) {
      const d = H(X - B.x, Z - B.z) || 1;
      B.vx = ((X - B.x) / d) * v;
      B.vz = ((Z - B.z) / d) * v;
      B.vy = 0;
      B.y = Math.max(B.y, R);
    }
    function lob(X, Y, Z, T, bend) {
      B.ax = bend ? (-(Z - B.z) / 20) * bend : 0;
      B.az = bend ? ((X - B.x) / 20) * bend : 0;
      B.vx = (X - B.x) / T - (B.ax * T) / 2;
      B.vz = (Z - B.z) / T - (B.az * T) / 2;
      B.vy = (Y - B.y) / T + 4.9 * T;
    }
    function* give(p, x) {
      const s = p.s,
        q = x.q,
        far = x.high || x.v > 15,
        foe = closest(men[1 - s], p.M.x, p.M.z),
        hot = dist(foe, p.M.x, p.M.z) < 2;
      if (q.run) q.run.t = Math.max(q.run.t, G.time + x.t + 0.6);
      if (B.st == 'hand') return yield* bowl(p, x);
      yield* kick(p, x.X, x.Z, far ? 0.33 : 0.25, far ? 0 : 9, far ? 1 : 0.6, () => {
        const t = x.t,
          M = q.M,
          D = H(x.X - B.x, x.Z - B.z),
          er = (hot ? 0.05 : 0.026) * (1 - edge(s) * (edge(s) > 0 ? 0.6 : 1.2)) * (x.high ? 1.3 : 1);
        let X = x.X,
          Z = x.Z;
        if (!x.n) {
          X += cl(M.x + M.vx * t * 0.8 - X, -2, 2) * 0.7;
          Z += cl(M.z + M.vz * t * 0.8 - Z, -2, 2) * 0.7;
        }
        const g = at(X - B.x, Z - B.z) + rn(-er, er) * 1.7,
          D1 = D * rn(1 - er, 1 + er);
        X = B.x + Math.sin(g) * D1;
        Z = B.z + Math.cos(g) * D1;
        if (x.high) lob(X, 0.55, Z, t, rn(-1, 1));
        else send(X, Z, x.v * rn(0.97, 1.04));
        B.to = q;
        B.aim = [X, Z];
        B.why = 'pass';
        q.from = p;
        N.pass++;
        G.passS = s;
        if (q.run && q.run.early && !q.run.early.done && local(s, M.x, 0)[0] > offLine(s) + 0.3) {
          G.flag = {q, e: q.run.early};
          G.flagT = G.time;
        }
        if (p.i && Math.random() < 0.4 && ['wg', 'st', 'cm', 'am', 's2', 'fb', 'wm'].includes(p.role)) {
          const [u, w] = local(s, p.M.x, p.M.z);
          if (u > 40) {
            const [a, b] = world(s, Math.min(u + rn(8, 13), offLine(s) - 0.8), w * 0.9);
            p.run = {x: a, z: b, t: G.time + 1.8};
          }
        } // give and go
      });
    }
    // out of the hand: he turns, the arm goes back, and over the shoulder it goes
    function* bowl(p, x) {
      const M = p.M,
        q = x.q;
      p.busy = true;
      const yaw = () => at(x.X - M.x, x.Z - M.z),
        e = G.time + 1;
      while (Math.abs(wrap(yaw() - M.yaw)) > 0.25 && G.time < e) {
        p.C = {d: yaw(), v: 1.2};
        yield 0;
      }
      M.arms = 'back';
      yield 0.3;
      M.arms = 'bowl';
      yield 0.1;
      p.busy = false;
      if (B.p !== p || B.st != 'hand') {
        M.arms = 0;
        return;
      }
      const D = H(x.X - B.x, x.Z - B.z),
        T = Math.max(0.5, D / 15);
      off(p);
      lob(x.X, 0.3, x.Z, T, 0);
      B.to = q;
      B.aim = [x.X, x.Z];
      B.why = 'pass';
      q.from = p;
      N.pass++;
      G.passS = p.s;
      yield 0.25;
      M.arms = 0;
    }
    function* clearIt(p) {
      const s = p.s,
        [u, w] = local(s, B.x, B.z);
      if (u < 13 && Math.abs(w) > 7 && cornerLeft(1 - s) && Math.random() < 0.6)
        return yield* kick(p, -A(s) * (L + 4), B.z + Math.sign(B.z) * 5, 0.25, 9, 0.7, () => {
          send(-A(s) * (L + 4), B.z + Math.sign(B.z) * 5, 13);
          B.vy = 2;
          B.why = 'clear';
        });
      const [X, Z] = world(s, u + rn(28, 42), cl(w * 1.3 + rn(-8, 8), -30, 30));
      yield* kick(p, X, Z, 0.3, 0, 1, () => {
        lob(X, 0.3, Z, rn(1.9, 2.5), 0);
        B.why = 'clear';
      });
    }
    function* punt(p) {
      const s = p.s,
        [X, Z] = world(s, rn(56, 68), rn(-16, 16)),
        throw_ = B.st == 'hand';
      if (throw_) {
        B.st = 'feet';
        B.y = R;
        B.x = p.M.x + Math.sin(p.M.yaw) * 0.5;
        B.z = p.M.z + Math.cos(p.M.yaw) * 0.5;
        B.vx = B.vz = 0;
        p.M.arms = 0;
      }
      p.C = {d: at(X - B.x, Z - B.z), v: 1.5};
      yield* kick(p, X, Z, 0.36, 0, 1, () => {
        const T = rn(2.5, 2.9);
        lob(X, 2.0, Z, T, 0);
        B.why = 'long';
        run(duel(X, Z, T));
      });
    }

    // ================================================================ in the air
    // two men go up for it. The better placed one gets it, more often than not
    function* duel(X, Z, T, win, then) {
      const hc = K('header'),
        up = 0.6,
        t0 = G.time + T,
        C = [0, 1].map(s =>
          closest(
            men[s].filter(p => p.i && !p.M.act && p !== B.by),
            X,
            Z
          )
        ),
        d = C.map(p => (p ? dist(p, X, Z) : 99));
      let h = win || (d[0] + rn(-3, 3) < d[1] + rn(-3, 3) ? C[0] : C[1]);
      const o_ = C[1 - h.s];
      B.to = h;
      const face = p => at(A(p.s), rn(-0.5, 0.5));
      const X_ = [[h, 0, 0]];
      if (o_ && o_ !== h && dist(o_, X, Z) < T * 7) X_.push([o_, 0.75, rn(-0.4, 0.4)]);
      for (const [p, a, b] of X_) p.job = {x: X - A(p.s) * (0.3 + a), z: Z + b, T: t0 - up, fast: true, face: face(p), air: true};
      yield () => G.time >= t0 - up || B.st != 'free';
      if (B.st != 'free') {
        X_.forEach(([p]) => {
          p.job = null;
        });
        return;
      }
      for (const [p, a] of X_) {
        if (!p.job || !p.job.air) continue;
        const M = p.M,
          wd = wrap(p.job.face - M.yaw) * 0.8,
          y = M.yaw + wd,
          hx = X - Math.sin(y) * (0.26 + a),
          hz = Z - Math.cos(y) * (0.26 + a);
        p.job = null;
        if (!M.act) M.play(hc, {wx: cl(hx - M.x - M.vx * 0.11, -1.6, 1.6), wz: cl(hz - M.z - M.vz * 0.11, -1.6, 1.6), wd, wt: 0.55});
      }
      yield () => G.time >= t0 - 0.012 || B.st != 'free';
      if (B.st != 'free' || H(B.x - X, B.z - Z) > 1.5) return;
      N.head = (N.head || 0) + 1;
      off(h);
      G.own = h.s;
      if (then) return then(h);
      const s = h.s,
        [u, w] = local(s, X, Z),
        q = closest(
          men[s].filter(p => p !== h && p.i && !p.M.act && dist(p, X, Z) > 5),
          X + A(s) * 8,
          Z
        );
      if (u > 32 && q && dist(q, X, Z) < 22) {
        const T1 = cl(dist(q, X, Z) / 12, 0.6, 1.3);
        lob(q.M.x + q.M.vx * T1 * 0.6, 0.5, q.M.z + q.M.vz * T1 * 0.6, T1, 0);
        B.to = q;
        B.aim = [q.M.x, q.M.z];
        B.why = 'nod';
      } else {
        const [x, z] = world(s, u + rn(15, 24), w + rn(-10, 10));
        lob(cl(x, -48, 48), 0.4, cl(z, -31, 31), rn(1.2, 1.6), 0);
        B.why = 'clear';
      }
    }
    function* crossing(p, box) {
      const s = p.s,
        a = A(s),
        f = Math.sign(p.M.z || 1),
        far = Math.random() < 0.6,
        Z = -f * (far ? rn(2.5, 6) : rn(-2.5, 1)),
        X = a * rn(43, 46.5),
        end = ending(s, 0.13, 9),
        h = closest(box, X, Z),
        D = H(X - B.x, Z - B.z),
        T = cl(D / 17, 1.0, 1.7);
      const def = closest(
          men[1 - s].filter(q => q.i && !q.M.act),
          X,
          Z
        ),
        cutOut = !end && cornerLeft(s) && Math.random() < 0.4,
        shutter = closest(
          men[1 - s].filter(q => q.i),
          B.x,
          B.z
        ),
        hits = !end && cornerLeft(s) && dist(shutter, B.x, B.z) < 2.6 && Math.random() < 0.5;
      yield* kick(p, X, Z, 0.33, 0, 1, () => {
        N.cross = (N.cross || 0) + 1;
        if (hits) {
          B.by = shutter;
          B.byT = G.time;
          B.why = 'block';
          return behind(a, f, rn(1, 4));
        }
        lob(X, 2.02, Z, T, rn(-2, 2));
        B.why = 'cross';
        run(
          duel(X, Z, T, end ? h : def, w => {
            if (end) return aimed(w, end, rn(13, 17));
            if (cutOut) {
              B.why = 'clear';
              return lob(-A(w.s) * (L + 3), 0.5, w.M.z + Math.sign(Z || 1) * 9, 0.9, 0);
            }
            const [u, v] = local(w.s, X, Z),
              [x, z] = world(w.s, u + rn(13, 24), v + rn(-14, 14));
            lob(x, 0.3, cl(z, -31, 31), rn(1.1, 1.6), 0);
            B.why = 'clear';
          })
        );
      });
    }

    // ================================================================ the shot and the keeper
    const REACH = [
      [1.15, 0.27, 1.45],
      [1.58, 0.33, 1.42],
      [1.98, 0.4, 1.29],
      [2.31, 0.47, 1.14],
      [2.6, 0.53, 0.93],
      [2.86, 0.6, 0.68]
    ];
    function reach(D) {
      let i = 0;
      while (i < 4 && D > REACH[i + 1][0]) i++;
      const a = REACH[i],
        b = REACH[i + 1],
        u = cl((D - a[0]) / (b[0] - a[0]), 0, 1);
      return [a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u];
    }
    function* shot(p, e) {
      const a = A(p.s),
        k = men[1 - p.s].find(q => !q.i),
        T = target(p.s, e, k);
      p.C = {d: at(a * L - B.x, -B.z), v: 3};
      const ok = yield* kick(p, T.x, T.z, 0.36, 0, 1, () => aimed(p, e, H(a * L - B.x, B.z) > 17 ? rn(23, 28) : rn(19, 24), T));
      if (!ok) p.look = G.time + 0.2;
    }
    // where it goes: past the keeper into the net, into his hands, or by the post
    function target(s, e, k) {
      const a = A(s),
        gx = a * L,
        kz = k ? k.M.z : 0,
        far = -Math.sign(B.z || rn(-1, 1));
      let g = Math.random() < 0.66 ? far : -far;
      const T = {res: e.k, a};
      if (e.k == 'save') {
        if (Math.abs(kz + g * 1.6) > 3.2) g = -g;
        const D = cl(rn(1.2, 2.7), 1.2, Math.max(1.25, 3.35 - kz * g)),
          [t, y] = reach(D);
        T.x = k.M.x - a * 0.3;
        T.z = kz + g * D;
        T.y = y;
        T.td = t;
      } else if (e.k == 'goal') {
        T.z = g * rn(2.3, 3.32);
        T.y = Math.random() < 0.55 ? rn(0.2, 0.7) : rn(1, 2.15);
        T.x = gx + a * 0.1;
        T.td = reach(cl(Math.abs(T.z - kz) - rn(0.55, 0.95), 1.2, 2.6))[0] - 0.03;
        T.dg = Math.sign(T.z - kz) || g;
        if (Math.random() < 0.14) T.dg = -T.dg;
      } else {
        const over = Math.random() < 0.42;
        T.z = over ? g * rn(0.3, 3.3) : g * rn(4.3, 7);
        T.y = over ? rn(3, 4.6) : rn(0.3, 2.6);
        T.x = gx + a * 0.4;
        T.td = 0.56;
        T.nod = over || Math.random() < 0.45;
      }
      T.g = g;
      return T;
    }
    function aimed(p, e, v, T) {
      const s = p.s,
        a = A(s),
        k = men[1 - s].find(q => !q.i);
      T = T || target(s, e, k);
      N.shot++;
      G.shotT = G.time;
      G.busyShot = true;
      G.shot = {x: B.x, z: B.z, a, t: G.time};
      // a man in the way can throw himself at it
      if (e.k == 'wide') {
        const D = H(T.x - B.x, T.z - B.z);
        for (const f of men[1 - s]) {
          if (!f.i || f.M.act) continue;
          const u = ((f.M.x - B.x) * (T.x - B.x) + (f.M.z - B.z) * (T.z - B.z)) / (D * D),
            l = u * D;
          if (l > 1.2 && l < 9 && H(B.x + (T.x - B.x) * u - f.M.x, B.z + (T.z - B.z) * u - f.M.z) < 1.15 && Math.random() < 0.8) return blocked(p, e, f, u, T, v);
        }
      }
      const D = H(T.x - B.x, T.z - B.z),
        t = Math.max(D / v, T.td + 0.07);
      lob(T.x, T.y, T.z, t, T.res == 'save' ? 0 : rn(-3, 3));
      B.why = 'shot';
      if (k && !T.nod)
        run(
          (function* () {
            yield Math.max(0, t - T.td);
            if (k.M.act) return;
            const g = T.res == 'goal' ? T.dg : T.g;
            k.job = null;
            k.M.yaw += wrap(at(-a, 0) - k.M.yaw) * 0.8;
            k.M.play(DB.kind.dive[0], {mir: g * a < 0 ? 0 : 1, to: 78});
          })()
        );
      run(
        (function* () {
          yield t;
          G.busyShot = false;
          yield* outcome(p, e, T, k);
        })()
      );
    }
    function blocked(p, e, f, u, T, v) {
      const t = (u * H(T.x - B.x, T.z - B.z)) / v,
        s = p.s;
      lob(f.M.x, rn(0.4, 1), f.M.z, t, 0);
      B.why = 'shot';
      run(
        (function* () {
          yield t;
          G.busyShot = false;
          if (on.cap) on.cap('Shot blocked', s);
          note(e);
          const c = cornerLeft(s),
            a = A(s);
          B.by = f;
          B.byT = G.time;
          B.ax = B.az = 0;
          G.stale = true;
          B.why = 'block';
          if (c && Math.random() < 0.7) behind(a, Math.sign(B.z || rn(-1, 1)), rn(3, 5));
          else {
            B.vx = -a * rn(1, 5);
            B.vz = rn(-6, 6);
            B.vy = rn(1, 4);
          }
        })()
      );
    }
    function behind(a, side, up) {
      // off somebody and over the line beside the goal: a corner
      const need = Math.max(0.12, (4.7 - B.z * side) / rn(7, 9.5)),
        run_ = Math.max(1.2, L + 0.6 - B.x * a);
      B.vz = side * rn(7, 9.5);
      B.vx = a * Math.min(11, (run_ / need) * 0.92);
      B.vy = up;
      B.ax = B.az = 0;
      G.stale = true;
      B.to = B.aim = null;
    }
    const cornerLeft = s => !!next(s, 'corner');
    function* outcome(p, e, T, k) {
      const s = p.s,
        a = A(s);
      if (e.k == 'goal') {
        G.nets[a > 0 ? 1 : 0] = {y: cl(B.y, 0.3, 2.2), z: B.z, t: 0, a: 0.75};
        B.net = {a};
        B.vx *= 0.12;
        B.vz *= 0.2;
        B.vy = 0;
        B.ax = B.az = 0;
        G.mode = 'stop';
        G.call = {k: 'goal', s, p, e};
        return;
      }
      if (e.k == 'save') {
        note(e);
        if (on.sound) on.sound('ooh');
        G.own = 1 - s;
        const c = cornerLeft(s) && Math.random() < 0.72;
        if (Math.random() < (c ? 0.3 : 0.5) || !k) {
          B.st = 'hand';
          B.p = k;
          B.vx = B.vz = B.vy = 0;
          k.got = G.time + 1.2;
          return;
        }
        B.by = k;
        B.byT = G.time;
        B.ax = B.az = 0;
        G.stale = true;
        B.why = 'block';
        if (c) behind(a, T.g, rn(1.5, 3.5));
        else {
          B.vx = -a * rn(2, 5);
          B.vz = T.g * rn(5, 9);
          B.vy = rn(1.5, 3);
        }
        return;
      }
      note(e);
      if (on.cap) on.cap(T.y > 2.6 ? 'Over the bar' : 'Just wide', s);
      if (on.sound) on.sound('ooh');
    }

    // ================================================================ tackles and fouls
    function tackles() {
      if (slideAt()) return;
      const t = G.press,
        p = B.p;
      if (!t || !p || !p.i || p.s == t.s || B.st != 'feet' || t.M.act || G.time < t.out || p.busy) return;
      const d = dist(t, B.x, B.z),
        card = next(t.s, 'card', 'red');
      if (d > 1.55 + cl(late(card) * 0.06, 0, 1)) return;
      const e = edge(p.s),
        loose = dist(p, B.x, B.z) > 0.95,
        [u] = local(t.s, B.x, B.z);
      if (card && late(card) > 0 && u > 18) return run(foul(t, p, card));
      if (d > 1.55) return;
      const rate = 1.05 + (loose ? 1.2 : 0) - e * 0.85 + (u < 20 ? -0.3 : 0);
      if (Math.random() > rate * 0.1) return;
      N.tackle++;
      const win = Math.random() < cl(0.55 - e * 0.42 + (loose ? 0.15 : 0), 0.08, 0.95);
      if (!win && fouls[t.s] > 0 && Math.random() < (u < 38 ? 0.1 : 0.3) * (1 - G.push[p.s]) && u > 18) return run(foul(t, p, null));
      run(stab(t, p, win));
    }
    // too far for a foot, at a run, and the other one is getting away: he goes to ground
    function slideAt() {
      const p = B.p;
      if (!p || !p.i || B.st != 'feet' || p.busy || G.time < (G.slideT || 0)) return false;
      const s = 1 - p.s,
        [u] = local(s, B.x, B.z);
      if (u < 15 && Math.abs(B.z) < 20) return false; // not in his own box
      for (const t of men[s]) {
        if (!t.i || t.M.act || G.time < t.out) continue;
        const M = t.M,
          X = B.x + p.M.vx * 0.33,
          Z = B.z + p.M.vz * 0.33,
          d = H(X - M.x, Z - M.z),
          v = H(M.vx, M.vz);
        if (d < 1.9 || d > 3.6 || v < 3.6 || Math.abs(wrap(at(X - M.x, Z - M.z) - at(M.vx, M.vz))) > 0.6) continue;
        const e = edge(p.s),
          card = next(s, 'card', 'red'),
          due = card && late(card) > -3;
        if (Math.random() > 0.06 + (due ? 0.25 : 0)) continue;
        G.slideT = G.time + rn(35, 80);
        N.slide = (N.slide || 0) + 1;
        const win = Math.random() < cl(0.5 - e * 0.4, 0.1, 0.9),
          bad = !win && (due || (fouls[s] > 0 && Math.random() < 0.5 * (1 - G.push[p.s])));
        run(slide(t, p, win, bad ? (card && late(card) > -6 ? card : null) : undefined));
        return true;
      }
      return false;
    }
    function* slide(t, p, win, card) {
      const M = t.M,
        e = DB.kind.slide[0],
        tw = e.hit / 30,
        X = B.x + p.M.vx * tw,
        Z = B.z + p.M.vz * tw,
        wd = wrap(at(X - M.x, Z - M.z) - M.yaw),
        c = carry(e, 0, e.hit, 0, 0),
        y = M.yaw + wd,
        k = c[1] + e.ball[1];
      t.out = G.time + 1.9;
      M.arms = 0;
      M.play(e, {wd, wt: 0.22, wx: cl(X - M.x - Math.sin(y) * k, -0.8, 0.8), wz: cl(Z - M.z - Math.cos(y) * k, -0.8, 0.8)});
      M.act.ox *= 0.3;
      M.act.oz *= 0.3;
      yield tw;
      if (G.mode != 'play' || B.p !== p || (B.st != 'feet' && B.st != 'glide') || H(B.x - X, B.z - Z) > 1.5) return;
      if (card !== undefined && dist(t, p.M.x, p.M.z) < 2.6) return void run(foul(t, p, card));
      if (!win) return;
      off(t);
      G.own = p.s;
      const g = Math.abs(B.z) > 20 ? at(Math.sin(y) * 0.6, Math.sign(B.z)) : y + rn(-0.5, 0.5),
        v = rn(6, 11);
      B.vx = Math.sin(g) * v;
      B.vz = Math.cos(g) * v;
      B.vy = rn(0.5, 2);
      B.why = 'tackle';
      p.out = G.time + 0.6;
      p.busy = false;
    }
    // foot out for the ball. Won: it is loose. Missed: he is out of it for a moment
    function* stab(t, p, win) {
      const M = t.M,
        tw = 0.2,
        X = B.x + p.M.vx * tw,
        Z = B.z + p.M.vz * tw;
      t.out = G.time + (win ? 0.35 : rn(0.7, 1.1));
      const [x, z] = strike(t, at(X - M.x, Z - M.z), tw, 8, 0.55, () => {
        if (!win || B.p !== p) return;
        off(t);
        G.own = p.s;
        const edgy = Math.abs(B.z) > 24 && Math.random() < 0.55,
          g = edgy ? at(rn(-1, 1), Math.sign(B.z)) : at(M.vx + (B.x - M.x) * 3, M.vz + (B.z - M.z) * 3) + rn(-0.8, 0.8),
          v = edgy ? rn(6, 10) : rn(2.5, 6);
        B.vx = Math.sin(g) * v;
        B.vz = Math.cos(g) * v;
        B.vy = rn(0, 1.2);
        B.why = 'tackle';
        p.out = G.time + rn(0.35, 0.7);
      });
      M.act.wx += cl(X - x, -0.4, 0.4);
      M.act.wz += cl(Z - z, -0.4, 0.4);
    }
    function* foul(t, p, e) {
      G.mode = 'stop';
      const f = K(pick(['fall_127_23', 'fall_127_24', 'fall_128_10']));
      t.out = G.time + 1;
      p.C = null;
      p.busy = false;
      if (!p.M.act) p.M.play(f, {});
      B.st = 'free';
      B.p = null;
      B.by = t;
      B.byT = G.time;
      B.vx = p.M.vx * 1.3 + rn(-1, 1);
      B.vz = p.M.vz * 1.3 + rn(-1, 1);
      B.vy = 0.5;
      G.stale = true;
      N.foul++;
      if (!e) fouls[t.s]--;
      if (on.sound) on.sound('whistle');
      G.call = {k: 'foul', s: p.s, t, p, e, x: p.M.x, z: p.M.z};
      yield 0;
    }

    // ================================================================ the ball
    function roll(b, dt) {
      // one small step of a ball nobody touches
      b.vx += b.ax * dt;
      b.vz += b.az * dt;
      b.x += b.vx * dt;
      b.z += b.vz * dt;
      if (b.y > R + 0.005 || b.vy > 0) {
        b.vy -= 9.8 * dt;
        b.y += b.vy * dt;
        if (b.y <= R) {
          b.y = R;
          b.ax = b.az = 0;
          if (b.vy < -1.1) {
            b.vy *= -0.52;
            b.vx *= 0.8;
            b.vz *= 0.8;
          } else b.vy = 0;
        }
      } else {
        b.y = R;
        const v = H(b.vx, b.vz),
          n = Math.max(0, v - (C0 + C1 * v) * dt),
          k = v > 0 ? n / v : 0;
        b.vx *= k;
        b.vz *= k;
      }
    }
    // behind the lines: the boards send it back, the crowd keeps it
    function stands() {
      const ax = Math.abs(B.x),
        az = Math.abs(B.z),
        sx = Math.sign(B.x),
        sz = Math.sign(B.z);
      if (ax < 57 && az < 38.4) return;
      if (B.y < 1 && ax < 60 && az < 41) {
        if (ax >= 57 && B.vx * sx > 0) {
          B.vx *= -0.35;
          B.x = sx * 57;
        }
        if (az >= 38.4 && B.vz * sz > 0) {
          B.vz *= -0.35;
          B.z = sz * 38.4;
        }
        B.ax = B.az = 0;
        return;
      }
      const d = Math.max(ax - 60.2, az - 41.2),
        y = 1.7 + d * 0.587;
      if (d > 0 && B.y < y) {
        B.vx = B.vz = B.vy = B.ax = B.az = 0;
        B.y = y;
      }
    }
    function ball(dt) {
      const p = B.p;
      B.tt += dt;
      const k = 1 - Math.exp(-dt * 2.1);
      G.bx += (B.x - G.bx) * k;
      G.bz += (B.z - G.bz) * k;
      if (B.st == 'feet' && p) {
        // small touches with the foot that is free
        const M = p.M,
          sp = H(M.vx, M.vz),
          h = sp > 0.5 ? at(M.vx, M.vz) : M.yaw,
          hx = Math.sin(h),
          hz = Math.cos(h);
        B.x += B.vx * dt;
        B.z += B.vz * dt;
        const f = Math.exp(-0.7 * dt);
        B.vx *= f;
        B.vz *= f;
        B.y += (R - B.y) * Math.min(1, dt * 12);
        const rx = B.x - M.x,
          rz = B.z - M.z,
          ah = rx * hx + rz * hz,
          sd = Math.abs(rx * hz - rz * hx),
          nr = 0.44 + 0.045 * sp,
          fa = 0.62 + 0.17 * sp;
        if (!B.pre && (ah < nr + 0.05 || sd > 0.3 + 0.03 * sp || ah > fa * 1.7) && B.tt > 0.16) {
          B.pre = G.time + 0.09;
          if (p.i) M.touch(B.x + B.vx * 0.09, R, B.z + B.vz * 0.09, 0.27, 0.09);
        }
        if (B.pre && G.time >= B.pre) {
          B.pre = 0;
          const T = 0.5,
            ft = (p.foot = -(p.foot || 1)) * 0.09,
            k = 1.18 / T;
          let vx = (M.x + M.vx * T + hx * fa + hz * ft - B.x) * k,
            vz = (M.z + M.vz * T + hz * fa - hx * ft - B.z) * k;
          const l = H(vx, vz),
            m = sp + 3.2;
          if (l > m) {
            vx *= m / l;
            vz *= m / l;
          }
          B.vx = vx;
          B.vz = vz;
          B.tt = 0;
        }
        if (H(rx, rz) > 2.6) {
          off(p);
          G.stale = true;
        } // too far ahead: anybody's ball
      } else if (B.st == 'glide') {
        const g = B.g;
        g.t += dt;
        const u = Math.min(1, g.t / g.d),
          u2 = u * u,
          u3 = u2 * u,
          a = 2 * u3 - 3 * u2 + 1,
          b = (u3 - 2 * u2 + u) * g.d,
          c = -2 * u3 + 3 * u2,
          e = (u3 - u2) * g.d;
        B.x = a * g.a[0] + b * g.v[0] + c * g.b[0] + e * g.w[0];
        B.z = a * g.a[1] + b * g.v[1] + c * g.b[1] + e * g.w[1];
        B.y += (R - B.y) * Math.min(1, dt * 14);
      } else if (B.st == 'hand' && p) {
        const l = joint(p.M, 9),
          r = joint(p.M, 13),
          c = Math.cos(p.M.yaw),
          s = Math.sin(p.M.yaw);
        B.x = (l[0] + r[0]) / 2;
        B.y = Math.max(R, (l[1] + r[1]) / 2);
        B.z = (l[2] + r[2]) / 2;
        if (p.M.arms == 'back' || p.M.arms == 'bowl') {
          B.x = r[0];
          B.y = r[1] + 0.08;
          B.z = r[2];
        } else if (p.M.arms) {
          B.x += s * 0.1;
          B.z += c * 0.1;
        } else if (!p.M.act) p.M.arms = 'hold';
      } else if (B.st == 'free') {
        roll(B, dt);
        stands();
        if (B.net) {
          const a = B.net.a;
          if (B.x * a > 54.05) {
            B.x = a * 54.05;
            B.vx *= -0.08;
          }
          if (B.x * a < 52.75) {
            B.x = a * 52.75;
            B.vx = 0;
          }
          if (Math.abs(B.z) > 3.5) {
            B.z = Math.sign(B.z) * 3.5;
            B.vz *= -0.2;
          }
        } else if (G.mode == 'play' && !G.busyShot) touch();
      }
    }
    // who gets a foot, a chest or a hand to it?
    function touch() {
      if (B.y > 1.5) return;
      let b = null,
        c = 9;
      const v = H(B.vx, B.vz);
      for (const p of all()) {
        if (p.M.act || (p.job && p.job.air) || (p === B.by && G.time < B.byT + 0.4) || G.time < p.out) continue;
        const box = !p.i && local(p.s, B.x, B.z)[0] < 16.5 && Math.abs(B.z) < 20,
          d =
            H(B.x - p.M.x - Math.sin(p.M.yaw) * 0.2, B.z - p.M.z - Math.cos(p.M.yaw) * 0.2) -
            (p === B.to ? 0.15 : 0) -
            (box ? 0.5 : 0) +
            (B.by && p.s != B.by.s ? 0.25 * G.push[B.by.s] : 0);
        if (d < 0.62 && d < c) {
          c = d;
          b = p;
        }
      }
      if (!b) {
        const q = B.to || (G.go && (G.go[0] && G.go[1] ? (dist(G.go[0], B.x, B.z) < dist(G.go[1], B.x, B.z) ? G.go[0] : G.go[1]) : G.go[0] || G.go[1])),
          T = 0.13;
        if (q && !q.M.act && q.i && !q.ready && B.y < 0.9 && dist(q, B.x + B.vx * T, B.z + B.vz * T) < 0.75 + H(q.M.vx, q.M.vz) * T) {
          q.ready = true;
          q.M.touch(B.x + B.vx * T * 0.9, Math.max(R, B.y), B.z + B.vz * T * 0.9, 0.38, T);
        }
        return;
      }
      const s = b.s,
        mate = G.passS == s && B.why == 'pass';
      if (b !== B.to && b.s != (B.by ? B.by.s : s) && v > 13 && Math.random() < 0.5) {
        B.by = b;
        B.byT = G.time;
        B.vx = -B.vx * rn(0.1, 0.3) + rn(-3, 3);
        B.vz = -B.vz * rn(0.1, 0.3) + rn(-3, 3);
        B.vy = rn(0, 2.5);
        B.to = null;
        G.stale = true;
        return;
      } // it hits him and comes off
      if (B.why == 'pass') {
        if (mate) N.passOk++;
        else N.cut++;
      }
      take(b);
    }
    function take(p) {
      if (G.flag && G.flag.q !== p) G.flag = null;
      if (G.own != p.s) {
        N.turn++;
        G.lostT = G.since = G.time;
      }
      G.own = p.s;
      const box = !p.i && local(p.s, B.x, B.z)[0] < 16.5 && Math.abs(B.z) < 20 && !(B.by && B.by.s == p.s && B.why == 'pass'),
        foe = closest(men[1 - p.s], p.M.x, p.M.z),
        e = dist(foe, p.M.x, p.M.z);
      if (!p.ready && p.i) p.M.touch(B.x, B.y, B.z, 0.3, 0.08);
      p.ready = false;
      B.pre = 0;
      B.p = p;
      B.to = B.aim = null;
      B.why = null;
      B.ax = B.az = 0;
      B.vy = 0;
      p.run = p.job = null;
      p.C = null;
      p.busy = false;
      p.got = G.time;
      p.look = G.time + (e < 2.5 ? rn(0.05, 0.2) : rn(0.1, 0.45));
      G.busyShot = false;
      if (box) {
        B.st = 'hand';
        B.vx = B.vz = 0;
        return;
      }
      B.st = 'feet';
      B.vx = B.vx * 0.14 + p.M.vx * 0.85;
      B.vz = B.vz * 0.14 + p.M.vz * 0.85;
      B.tt = 0.1;
      const T = p.i ? dribble(p) : {d: p.M.yaw, v: 1};
      T.v = Math.min(T.v, 3.4);
      p.C = T;
    }

    // ================================================================ the rules: where the play stops
    function rules() {
      if (G.mode != 'play' || G.call || B.st == 'hand') return;
      const ax = Math.abs(B.x),
        az = Math.abs(B.z);
      if (G.flag && B.p === G.flag.q) {
        const f = G.flag;
        G.flag = null;
        return stop({k: 'offside', s: 1 - f.e.s, e: f.e, x: B.x, z: B.z, t: f.q});
      }
      if (az > W + 0.12 && ax < L + 0.1) {
        const p = B.p || B.by;
        return stop({k: 'throwin', s: p ? 1 - p.s : 1 - G.own, x: cl(B.x, -51, 51), z: Math.sign(B.z)});
      }
      if (ax > L + 0.12 && !G.busyShot) {
        const a = Math.sign(B.x),
          s = A(0) == a ? 0 : 1,
          p = B.p || B.by,
          c = next(s, 'corner');
        if (p && p.s != s && c) return stop({k: 'corner', s, z: Math.sign(B.z || 1), e: c});
        return stop({k: 'goalkick', s: 1 - s});
      }
    }
    function stop(c) {
      G.call = c;
      G.mode = 'stop';
      for (const p of all()) {
        p.run = null;
        p.busy = false;
        if (p.job && p.job.air) p.job = null;
      }
      G.press = G.cover = null;
      G.go = null;
    }
    // the referee ends the half. Nobody plays on: the ball is left alone and rolls to a stop, and every man slows down and walks a few steps towards the middle
    function halt() {
      stop(null);
      G.flag = null;
      G.busyShot = false;
      B.to = B.aim = B.net = null;
      if (B.p) {
        B.vx = B.p.M.vx * 0.35;
        B.vz = B.p.M.vz * 0.35;
        B.vy = 0;
        B.st = 'free';
        B.p = null;
      }
      const v = H(B.vx, B.vz);
      if (v > 2) {
        B.vx *= 2 / v;
        B.vz *= 2 / v;
      }
      B.ax = B.az = 0;
      for (const p of G.all) {
        const M = p.M,
          d = H(M.x, M.z) || 1,
          k = Math.min(d, rn(4, 9)) / d;
        p.run = p.mark = p.C = p.aim = null;
        p.busy = false;
        M.arms = 0;
        M.tch = null;
        p.job = {x: M.x * (1 - k), z: M.z * (1 - k), v: rn(0.9, 1.35), face: at(-M.x, -M.z)};
      }
    }
    function place(p, x, z, yaw) {
      const M = p.M;
      M.act = null;
      M.arms = 0;
      M.armk = 0;
      M.x = M.sx = x;
      M.z = M.sz = z;
      M.yaw = M.syaw = M.gyaw = yaw == null ? at(B.x - x, B.z - z) : yaw;
      M.vx = M.vz = M.ax = M.az = M.sw = 0;
      M.gx = M.gz = 0;
      M.or.fill(0);
      M.ov.fill(0);
      M.oh.fill(0);
      M.rate = 1;
      M.tch = null;
      M.lk.forEach(l => {
        l.on = false;
        l.ox = l.oz = l.tx = l.ty = l.tz = 0;
      });
      M.start(K('m_idle_neutral_01').a + Math.floor(rn(0, 200)), 0);
      p.job = p.run = p.C = null;
      p.still = true;
      p.busy = false;
      p.out = 0;
      p.aim = null;
    }
    function* cut(f) {
      G.look = null;
      G.fade = 1;
      yield 0.17;
      TK.length = Math.min(TK.length, 1);
      f();
      G.snap = true;
      G.fade = 0;
      yield 0.05;
    }
    // everybody at his post for a free ball at this place
    function post(s, x, z, taker, far) {
      G.own = s;
      G.since = G.time;
      B.x = G.bx = x;
      B.z = G.bz = z;
      B.y = R;
      B.vx = B.vz = B.vy = B.ax = B.az = 0;
      B.net = null;
      B.p = null;
      B.to = null;
      B.st = 'dead';
      G.busyShot = false;
      for (const p of all()) {
        p.att = p.s == s;
        p.sees = 0;
        p.mark = null;
        const [X, Z] = spot(p);
        let e = H(X - x, Z - z),
          k = p.s != s && e < far ? far / Math.max(0.5, e) : 1;
        place(p, cl(x + (X - x) * k + rn(-1, 1), -51.5, 51.5), cl(z + (Z - z) * k + rn(-1, 1), -33, 33));
      }
    }
    function live(p) {
      B.p = p;
      B.st = 'feet';
      B.tt = 0;
      G.own = p.s;
      G.mode = 'play';
      p.got = G.time;
      p.look = G.time;
      for (const q of all()) if (!q.keep) q.job = null;
    }
    const taker = (s, x, z) =>
      closest(
        men[s].filter(p => p.i && p.role != 'st'),
        x,
        z
      );

    const RESTART = {
      *throwin(c) {
        N.throwin++;
        yield 0.55;
        const z = c.z * (W + 0.25),
          x = c.x;
        let p;
        yield* cut(() => {
          post(c.s, x, z, null, 3.5);
          p = taker(c.s, x, z);
          place(p, x, z, c.z > 0 ? PI : 0);
          men[c.s]
            .filter(q => q !== p && q.i)
            .sort((u, v) => dist(u, x, z) - dist(v, x, z))
            .slice(0, 3)
            .forEach((q, i) => {
              const a = A(c.s),
                [X, Z] = [
                  [x + a * 9, z - c.z * 3],
                  [x - a * 5, z - c.z * 9],
                  [x + a * 4, z - c.z * 13]
                ][i];
              place(q, cl(X, -50, 50), Z);
            });
          B.st = 'hand';
          B.p = p;
          p.M.arms = 'over';
        });
        yield rn(0.7, 1.1);
        const O = men[c.s]
            .filter(q => q !== p && q.i && dist(q, x, z) < 19 && dist(q, x, z) > 3)
            .map(q => ({q, k: Math.min(6, dist(closest(men[1 - c.s], q.M.x, q.M.z), q.M.x, q.M.z)) - dist(q, x, z) * 0.12 + rn(0, 1)}))
            .sort((a, b) => b.k - a.k),
          q = (O[0] || {}).q || near(c.s, x, z, p),
          T = cl(dist(q, x, z) / 11, 0.55, 1.3);
        p.job = {x: p.M.x, z: p.M.z, v: 1, face: at(q.M.x - p.M.x, q.M.z - p.M.z)};
        yield 0.35;
        p.M.arms = 'throw';
        yield 0.1;
        const X = q.M.x + q.M.vx * T * 0.7,
          Z = cl(q.M.z + q.M.vz * T * 0.7, -32, 32);
        off(p);
        lob(X, 0.4, Z, T, 0);
        B.to = q;
        B.aim = [X, Z];
        B.why = 'throw';
        G.mode = 'play';
        p.look = 0;
        yield 0.3;
        p.M.arms = 0;
        p.job = null;
      },
      *goalkick(c) {
        N.goalkick++;
        yield 0.9;
        let k;
        yield* cut(() => {
          const a = A(c.s);
          post(c.s, -a * 47, rn(-6, 6), null, 16);
          k = men[c.s].find(p => !p.i);
          place(k, B.x - a * 1.3, B.z - 0.2, (a * PI) / 2);
        });
        yield rn(0.6, 1);
        live(k);
        k.C = {d: (A(c.s) * PI) / 2, v: 0};
        k.busy = true;
        const O = passes(k).filter(x => x.ok > 0.85 && !x.high && x.q.role != 'st'),
          x = O[0];
        k.busy = false;
        if (x && Math.random() < 0.55) yield* give(k, x);
        else yield* punt(k);
      },
      *foul(c) {
        const {t, e, s} = c;
        if (!t) return;
        if (e) {
          G.view = 'near';
          G.star = t;
          yield 0.7;
          t.job = {x: t.M.x + t.M.vx * 0.35, z: t.M.z + t.M.vz * 0.35, v: 2};
          t.M.arms = 'out';
          const M = t.M,
            r = G.ref,
            side = r.M.x > M.x ? 1 : -1; // he ends beside him, so that both faces can be seen
          let off = 2.7, // he runs until three steps from him and walks the rest
            rx = M.x + side * off,
            rz = M.z - 0.2;
          if (H(r.M.x - rx, r.M.z - rz) > 9) {
            r.M.x = r.M.sx = rx + (rx > M.x ? 6 : -6);
            r.M.z = r.M.sz = rz - 3;
          }
          r.job = {x: rx, z: rz, v: 5};
          yield until(() => {
            const near = H(r.M.x - rx, r.M.z - rz) < (off > 2 ? 0.8 : 0.35);
            if (near && off > 2) {
              off = 1.4;
              r.job.v = 1.7;
            } else if (near) return true;
            r.job.x = rx = M.x + side * off;
            r.job.z = rz = M.z - 0.2;
          }, 3.6);
          r.M.look = t.M;
          t.M.arms = 0;
          r.M.arms = 'card';
          G.cardup = e.k;
          note(e);
          t.job = {x: t.M.x, z: t.M.z, v: 1, face: at(r.M.x - t.M.x, r.M.z - t.M.z)};
          r.job = {x: rx, z: rz, v: 1, face: at(t.M.x - rx, t.M.z - rz)};
          yield 1.9;
        } else yield 1.1;
        let q;
        const x = cl(c.x, -47, 47),
          z = cl(c.z, -32, 32);
        yield* cut(() => {
          G.ref.M.arms = 0;
          G.ref.M.look = B;
          G.cardup = null;
          G.ref.job = null;
          G.view = 'tv';
          if (e && e.k == 'red') sendOff(t);
          post(s, x, z, null, 9.2);
          q = taker(s, x, z);
          place(q, x - A(s) * 1.1, z, (A(s) * PI) / 2);
        });
        yield rn(0.5, 0.8);
        live(q);
        q.C = {d: (A(s) * PI) / 2, v: 0};
      },
      *offside(c) {
        if (on.sound) on.sound('whistle');
        note(c.e);
        c.t.C = {d: c.t.M.yaw, v: 1};
        B.p = c.t;
        yield 1.2;
        let q;
        const s = c.s,
          x = cl(c.x, -47, 47),
          z = cl(c.z, -31, 31);
        yield* cut(() => {
          post(s, x, z, null, 9.2);
          q = taker(s, x, z);
          place(q, x - A(s) * 1.1, z, (A(s) * PI) / 2);
        });
        yield 0.5;
        live(q);
        q.C = {d: (A(s) * PI) / 2, v: 0};
      },
      *corner(c) {
        const s = c.s,
          a = A(s),
          f = c.z,
          e = c.e;
        yield 0.6;
        let tk, end, Z, h, def;
        yield* cut(() => {
          post(s, a * 52.1, f * 33.6, null, 9.2);
          tk =
            closest(
              men[s].filter(p => ['cm', 'am', 'hm', 'wg', 'wm'].includes(p.role)),
              a * 40,
              f * 30
            ) || near(s, a * 40, f * 30);
          place(tk, a * 53.4, f * 35.2);
          const S = [
              [46.8, 1],
              [45, -3.2],
              [43, 2.8],
              [41.5, -1],
              [47.5, -4.6]
            ],
            up = men[s].filter(p => p !== tk && p.i && !['fb', 'hm', 'dm'].includes(p.role)).slice(-5);
          up.forEach((p, i) => place(p, a * S[i][0], S[i][1] * f));
          const D = men[1 - s].filter(p => p.i && p.role != 'st');
          D.forEach((p, i) => {
            const q =
              i < 5
                ? [S[i][0] + 1.1, S[i][1] + rn(-0.5, 0.5)]
                : [
                    [50.8, 3.2],
                    [44.5, 0.2],
                    [39, 5],
                    [38, -4]
                  ][(i - 5) % 4];
            place(p, a * q[0], q[1] * f);
          });
          const k = men[1 - s].find(p => !p.i);
          if (k) place(k, a * 51.4, f * 0.6);
          Z = [a * rn(44.5, 47), f * rn(-3, 2)];
          G.view = 'corner';
          G.star = tk;
          for (const p of all()) if (p !== tk) p.job = {x: p.M.x + rn(-0.8, 0.8), z: p.M.z + rn(-0.8, 0.8), v: 1.4};
        });
        note(e);
        yield 1.1;
        end = ending(s, 0.15, 9);
        h = closest(
          men[s].filter(p => p.i && p !== tk),
          Z[0],
          Z[1]
        );
        def = closest(
          men[1 - s].filter(p => p.i),
          Z[0],
          Z[1]
        );
        for (const p of men[s]) if (p !== tk && p.job) p.job = {x: p.job.x + a * rn(0.5, 2), z: p.job.z + rn(-1.5, 1.5), v: 4.5};
        G.own = s;
        B.p = tk;
        B.st = 'feet';
        B.tt = 0;
        G.view = 'tv';
        G.look = {x: a * 46, z: f * 11}; // the picture shows the box, not the flag
        const T = cl(H(Z[0] - B.x, Z[1] - B.z) / 18, 1.3, 1.9);
        yield* kick(tk, Z[0], Z[1], 0.36, 0, 1, () => {
          G.mode = 'play';
          lob(Z[0], 2.02, Z[1], T, -f * a * rn(1, 4));
          B.why = 'cross';
          run(
            (function* () {
              yield T - 0.7;
              for (const p of all()) if (p.job && !p.job.air) p.job = null;
              yield 0.8;
              G.look = null;
            })()
          );
          run(
            duel(Z[0], Z[1], T, end ? h : def, w => {
              if (end) return aimed(w, end, rn(13, 17));
              const [u, v] = local(w.s, Z[0], Z[1]),
                [x, z] = world(w.s, u + rn(14, 26), v + rn(-14, 14));
              lob(x, 0.3, cl(z, -31, 31), rn(1.2, 1.7), 0);
              B.why = 'clear';
            })
          );
        });
      },
      *goal(c) {
        const {s, p, e} = c;
        note(e);
        if (on.sound) on.sound('goal');
        yield 0.55;
        yield* party(p, s);
        if (on.replay) {
          on.replay(G.shot);
          yield () => !G.rp;
        }
        yield* cut(() => kickoff(1 - s));
        yield* begin(1 - s);
      }
    };
    function sendOff(t) {
      // a red card: he leaves, and the holding midfielder or the second striker covers the gap
      const s = t.s;
      t.off = true;
      t.job = t.run = t.mark = t.C = null;
      place(t, 0, -43);
      men[s] = men[s].filter(q => q !== t);
      const h = men[s].find(q => ['s2', 'am', 'cm', 'st'].includes(q.role) && !['s2', 'am', 'cm', 'st'].includes(t.role));
      if (h) {
        h.role = t.role;
        h.side = t.side;
      }
      if (t.i == 0) {
        const g = men[s].find(q => q.i);
        g.i = 0;
        g.role = 'gk';
      }
      for (let k = 0; k < 11; k++) if (P[s][k] === t) P[s][k] = h || men[s][5];
    }

    // ---- goal! He runs to the corner, the others after him
    function* party(p, s) {
      const a = A(s),
        c = Math.sign(p.M.z || rn(-1, 1)),
        X = a * rn(41, 46),
        Z = c * rn(25, 28);
      G.view = 'party';
      G.star = p;
      for (const q of all()) {
        q.job = q.run = q.mark = null;
      }
      yield until(() => !p.M.act, 0.7);
      if (p.M.act) p.M.stop();
      p.job = {x: X, z: Z, v: 6, fast: true};
      yield 0.35;
      p.M.arms = pick(['out', 'up', 'one', 'out']);
      const F = men[s]
        .filter(q => q.i && q !== p)
        .sort((u, v) => dist(u, X, Z) - dist(v, X, Z))
        .slice(0, 5);
      // they gather behind him and beside him, so that he can be seen from in front. Each goes to the side he comes from
      const speed = F.map(() => rn(5.2, 6.2));
      const gather = (x, z, yaw) => {
        const back = yaw + PI,
          from = q => wrap(Math.atan2(q.M.x - x, q.M.z - z) - back);
        F.sort((u, v) => from(u) - from(v)).forEach((q, i) => {
          const g = back + (i - (F.length - 1) / 2) * 0.72;
          q.job = {x: x + Math.sin(g) * 1.4, z: z + Math.cos(g) * 1.4, v: speed[i], fast: true};
        });
      };
      gather(X, Z, at(X - p.M.x, Z - p.M.z));
      F.forEach((q, i) => i % 2 && (q.M.arms = pick(['up', 'one'])));
      // now nobody looks at the ball: he looks up to the stand, the others at him, the beaten side at the grass
      const spot = (m, far, y) => ({
        y,
        get x() {
          return m.x + Math.sin(m.yaw) * far;
        },
        get z() {
          return m.z + Math.cos(m.yaw) * far;
        }
      });
      men[s].forEach(q => (q.M.look = q === p ? spot(q.M, 8, 4.5) : spot(p.M, 0, 1.6)));
      men[1 - s].forEach(q => (q.M.look = spot(q.M, 2, 0)));
      men[1 - s].forEach(q => {
        if (q.i && Math.random() < 0.4)
          run(
            (function* () {
              yield rn(0.8, 1.6);
              if (!q.M.act) q.M.play(K('m_idle_angry_01'), {still: true});
            })()
          );
      });
      yield until(() => dist(p, X, Z) < 1.2, 4.2);
      p.M.arms = 0;
      const stop = {x: p.M.x + p.M.vx * 0.22, z: p.M.z + p.M.vz * 0.22},
        slow = q => until(() => H(q.M.vx, q.M.vz) < 0.9, 0.9);
      p.job = {...stop, v: 1.5, face: p.M.yaw};
      gather(stop.x, stop.z, p.M.yaw);
      yield slow(p);
      const cheer = pick(['m_cheer_05', 'm_cheer_03']);
      if (!p.M.act) p.M.play(K(cheer), {still: true});
      p.M.look = Object.assign(spot(p.M, 8, 1), {y: cheer == 'm_cheer_05' ? 6.4 : 3, up: true}); // the first one bends forward, so he lifts his head
      G.view = 'hero'; // from close by, now that he stands still
      F.forEach(q =>
        run(
          (function* () {
            yield until(() => dist(q, q.job ? q.job.x : q.M.x, q.job ? q.job.z : q.M.z) < 0.7, 2.4);
            q.M.arms = 0;
            q.job = {x: q.M.x + q.M.vx * 0.2, z: q.M.z + q.M.vz * 0.2, v: 1.5, face: at(p.M.x - q.M.x, p.M.z - q.M.z)};
            yield slow(q);
            if (!q.M.act) q.M.play(K(pick(['m_cheer_03', 'm_cheer_04', 'm_claphands_01'])), {still: true});
          })()
        )
      );
      yield 3;
      for (const q of all()) {
        q.M.arms = 0;
        q.job = null;
        q.M.look = B;
      }
    }
    function kickoff(s) {
      const a = A(s);
      post(s, 0, 0, null, 9.5);
      for (const p of all()) {
        const b = A(p.s),
          [u, w] = p.i ? DEFEND[p.role](54, 0, p.side) : [3, 0],
          [x, z] = world(p.s, p.i ? Math.min(51, u + 4) : u, w * 1.25);
        let X = x;
        if (p.s != s && H(X, z) < 9.6) X = -b * 9.7;
        place(p, X, z);
      }
      const f = men[s].find(p => p.role == 'st') || men[s][men[s].length - 1],
        m = near(s, -a * 9, 4, f);
      place(f, -a * 0.6, 0.15, (a * PI) / 2);
      place(m, -a * 9, -a * 5, (a * PI) / 2);
      place(G.ref, a * 3, -8);
      G.view = 'tv';
      G.starter = [f, m];
    }
    function* begin(s) {
      const [f, m] = G.starter;
      yield 0.9;
      if (on.sound) on.sound('whistle');
      live(f);
      f.busy = true;
      f.C = {d: f.M.yaw, v: 0};
      const D = dist(m, B.x, B.z),
        v = rollSpeed(D, 6);
      f.busy = false;
      yield* give(f, {q: m, X: m.M.x, Z: m.M.z, v, t: rollTime(v, D), high: 0, n: 0});
      G.run = true;
    }
    function* story() {
      kickoff(0);
      yield* begin(0);
      while (true) {
        const c = G.call,
          quiet = !G.busyShot && B.st != 'free' && !(B.p && local(B.p.s, B.x, 0)[0] > 72);
        if (G.half == 1 && G.clock >= 45 && !c && quiet) {
          if (on.sound) on.sound('whistle');
          halt();
          G.run = false;
          G.ht = true;
          if (on.cap) on.cap('Half time', -1);
          yield 1.6;
          yield* cut(() => {
            G.half = 2;
            G.ht = false;
            kickoff(1);
          });
          yield* begin(1);
          continue;
        }
        if (G.clock >= 90 && !c && quiet && !must()) {
          G.run = false;
          halt();
          if (on.sound) on.sound('end');
          const w = G.sc[0] > G.sc[1] ? 0 : G.sc[1] > G.sc[0] ? 1 : -1;
          if (w >= 0)
            men[w].forEach(p =>
              run(
                (function* () {
                  yield rn(0.2, 1.4);
                  if (!p.M.act) p.M.play(K(pick(['m_cheer_03', 'm_cheer_04', 'm_cheer_05', 'm_claphands_01'])), {still: true});
                })()
              )
            );
          G.done = true;
          if (on.end) on.end(G);
          return;
        }
        if (c) {
          G.call = null;
          const hold = c.k == 'goal' || (c.k == 'foul' && c.e);
          if (hold) G.run = false;
          yield* RESTART[c.k](c);
          G.run = true;
          continue;
        }
        yield 0;
      }
    }
    run(story());
    let tick = 0;
    G.step = dt => {
      G.time += dt;
      if (G.run && !G.done) {
        G.clock = Math.min(G.half == 1 ? 45 : 90, G.clock + dt * (o.rate || 0.32) * cl((92 - G.clock) / (must() * 6 + 1), 0.35, 1));
        if (G.mode == 'play') {
          N.play += dt;
          if (B.p || B.st == 'free') N['own' + G.own] += dt;
        }
      }
      scripts(dt);
      tick -= dt;
      if (tick <= 0) {
        tick += 0.1;
        sense();
      }
      think();
      for (const p of G.all) p.M.step(dt);
      apart(dt);
      ball(dt);
      rules();
    };
    // he does not want to wait: everything stops where it is, and the list is brought to its end
    G.finish = () => {
      if (G.done) return [];
      const rest = G.ev.filter(e => !e.done && MUST.includes(e.k)).sort((a, b) => a.m - b.m);
      TK.length = 0;
      halt();
      B.vx = B.vy = B.vz = 0;
      B.y = R;
      G.run = G.ht = false;
      G.fade = 0;
      G.cardup = G.rp = G.look = null;
      G.view = 'tv';
      G.snap = true;
      G.half = 2;
      for (const e of rest) {
        e.done = true;
        e.m = cl(Math.max(e.m, G.clock), 0.1, 90);
        if (e.k == 'goal') G.sc[e.s]++;
      }
      G.clock = 90;
      G.done = true;
      return rest;
    };
    G.name = s => o.names[s];
    G.A = A;
    G.men = men;
    return G;
  }
  return {create, NUM};
})();
if (typeof module != 'undefined') module.exports = GAME;

// What the viewer sees: the men, the cameras, the replays.
var VIEW = (function () {
  const T = THREE,
    H = Math.hypot,
    PI = Math.PI;
  const cl = (v, a, b) => (v < a ? a : v > b ? b : v);
  const near0 = a => Math.atan2(Math.sin(a), Math.cos(a)); // the same angle, between half a turn left and half a turn right
  const W = 95; // numbers kept per man and picture: place, direction, hips, 22 joints
  const DOWN = 3.6,
    UP = 5,
    WAIT = 1.2; // seconds: from under the roof to its place, back up after the final whistle, and the wait before that

  function make(canvas, q = {}) {
    const R = new T.WebGLRenderer({canvas, antialias: q.aa !== false, powerPreference: 'high-performance', preserveDrawingBuffer: !!q.keep});
    R.outputEncoding = T.sRGBEncoding;
    R.toneMapping = T.ACESFilmicToneMapping;
    R.toneMappingExposure = 1.12;
    R.shadowMap.enabled = true;
    R.shadowMap.type = T.PCFSoftShadowMap;
    const S = new T.Scene();
    S.fog = new T.Fog('#132238', 45, 290);
    ST.pitch(S);
    ST.sky(S);
    const blades = ST.tufts(S),
      nets = [ST.goal(S, 1), ST.goal(S, -1)],
      corners = ST.flags(S),
      ball = ST.ball(S),
      lit = ST.light(S, q.shadow || 2048),
      shade = ST.shades(S, 23),
      C = new T.PerspectiveCamera(16, 1.3, 1, 300);
    const V = {R, S, C, men: [], crowd: null, ratio: q.ratio || Math.min(2, window.devicePixelRatio || 1), w: 0, h: 0, zoom: 1, mode: 'tv', far: 0, lush: true};
    const cam = {p: [0, 18, 66], t: [0, 1, 0], f: 16},
      old = [];
    let G = null;

    V.ring = new T.Mesh(
      new T.RingGeometry(0.4, 0.5, 40).rotateX(-PI / 2),
      new T.MeshBasicMaterial({color: '#ffffff', transparent: true, opacity: 0, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2})
    );
    V.ring.visible = false;
    V.ring.renderOrder = 2;
    S.add(V.ring);

    // ---- both clubs: shirts, faces, supporters. names = [both names in full, both names short]
    V.teams = (t, names) => {
      V.ink = t.map(x => x.c);
      V.ringS = null;
      for (const o of old.splice(0)) {
        S.remove(o);
        if (o.geometry && !o.isSkinnedMesh) o.geometry.dispose();
      }
      V.men = [];
      if (V.stand) {
        S.remove(V.stand);
        V.crowd.free();
        V.stand.traverse(o => {
          if (!o.isMesh) return;
          o.geometry.dispose();
          o.material.dispose();
        });
      }
      for (const x of V.trash || []) x.dispose();
      V.stand = new T.Group();
      V.crowd = ST.stands(V.stand, t, names, S.fog);
      corners.colour(t[0].crowd[0]);
      if (V.flat) V.crowd.thin();
      S.add(V.stand);
      const kits = t.map(x => PL.kit(x.kit)),
        gk = t.map(x => PL.kit(x.keeper, 512)),
        black = PL.kit({shirt: '#17181a', trim: '#d9e021', shorts: '#17181a', socks: '#17181a', ink: '#17181a', boots: '#151515'}, 512);
      V.trash = [...kits, ...gk, black];
      const dress = m => {
        m.mesh.receiveShadow = true;
        S.add(m.mesh);
        old.push(m.mesh);
        V.trash.push(m.mesh.material, m.mesh.skeleton);
        V.men.push(m);
      };
      // a mixed squad: faces and skin tones shared out so that neighbours differ. Everybody has his own boots, some wear a winter shirt under the short one, a few of those gloves
      const heads = [
        [4, 1],
        [3, 1],
        [7, 1],
        [0, 1],
        [1, 1],
        [2, 1],
        [5, 1],
        [8, 1],
        [7, 0.66],
        [3, 0.82],
        [6, 1],
        [9, 1],
        [10, 1],
        [11, 1],
        [2, 0.74],
        [7, 0.8],
        [5, 0.9],
        [0, 1]
      ];
      const boots = ['#ffffff', '#161616', '#d8ff3e', '#ff5a1f', '#19c3ff', '#f4f4f4', '#ff2d6f', '#ffd21f'],
        by = [1, 5, 7, 11, 13][Math.floor(Math.random() * 5)];
      let k = Math.floor(Math.random() * 18);
      for (const s of [0, 1])
        for (let i = 0; i < 11; i++) {
          const [head, tone] = heads[k % 18],
            keeper = i == 0,
            wear = keeper ? t[s].keeper : t[s].kit,
            cold = keeper || (k * 7 + i) % 10 < 3;
          const m = PL.man({
            kit: (keeper ? gk : kits)[s],
            ink: wear.ink,
            low: wear.low,
            edge: wear.edge,
            n: GAME.NUM[i],
            head,
            tone,
            boot: boots[(k * 3 + i) % 8],
            layer: cold ? (keeper ? wear.shirt : ['#ffffff', '#141414', wear.sleeve][k % 3]) : null,
            glove: keeper ? wear.glove : cold && k % 2 ? '#141414' : null,
            captain: i == 5
          });
          k += by;
          const tall = i == 0 ? 1.04 : i == 2 || i == 3 || i == 9 ? 1.03 : 0.97 + ((i * 7) % 5) * 0.012,
            broad = tall * (0.975 + ((k * 5) % 7) * 0.009);
          m.mesh.scale.set(broad, tall, broad);
          dress(m);
        }
      const r = PL.man({kit: black, ink: '#17181a', n: 0, head: 10, tone: 1});
      r.u.num.value.set(-1, 20, 0, 0);
      dress(r);
      V.men.forEach((m, i) => (m.own = (i * 0.618) % 1)); // a number of his own, so that nobody breathes or blinks together
      V.card = new T.Mesh(new T.PlaneGeometry(0.085, 0.12), new T.MeshBasicMaterial({color: '#f5d21c', side: T.DoubleSide}));
      V.card.visible = false;
      S.add(V.card);
      old.push(V.card);
    };
    V.size = (w, h) => {
      if (w == V.w && h == V.h && V.pr == V.ratio) return;
      V.w = w;
      V.h = h;
      V.pr = V.ratio;
      R.setPixelRatio(V.ratio);
      R.setSize(w, h, false);
      C.aspect = w / h;
    };
    V.game = g => {
      G = g;
      V.rec = [];
      V.rt = V.rest = 0;
      nets.forEach(n => (n.hit = {y: 1, z: 0, t: 9, a: 0}));
    };
    // for a slower phone: only the soft patches under the men in place of worked-out shadows, half the crowd, no standing blades
    V.simple = () => {
      V.flat = true;
      V.lush = false;
      lit.L.castShadow = false;
      shade.foot.material.opacity = 0.62;
      shade.long.visible = false;
      if (V.crowd) V.crowd.thin();
    };

    // ---- memory of the last seconds, for the replay
    V.keep = dt => {
      V.rt += dt;
      if (V.rt < 1 / 30) return;
      V.rt -= 1 / 30;
      const f = new Float32Array(3 + 23 * W);
      f.set([G.B.x, G.B.y, G.B.z]);
      G.all.forEach((p, i) => {
        f.set([p.M.x, p.M.z, p.M.yaw, p.M.h[0], p.M.h[1], p.M.h[2]], 3 + i * W);
        f.set(p.M.q, 9 + i * W);
      });
      f.time = G.time;
      V.rec.push(f);
      if (V.rec.length > 330) V.rec.shift();
    };
    V.replay = shot => {
      const r = V.rec,
        from = r.findIndex(f => f.time >= shot.t - 1.9),
        to = r.findIndex(f => f.time >= shot.t + 1.75);
      if (from < 0) return;
      G.rp = {i: from, e: to < 0 ? r.length - 1 : to, shot, cam: window.RC || (Math.random() < 0.5 ? 'behind' : 'side')};
      G.snap = true;
    };

    // ---- everybody into his pose
    const wear = (m, x, z, yaw, h, joints) => {
      for (let k = 0; k < 22; k++) m.bones[k].quaternion.set(joints[k * 4 + 1], joints[k * 4 + 2], joints[k * 4 + 3], joints[k * 4]);
      m.bones[0].position.set(h[0], h[1], h[2]);
      m.mesh.position.set(x, 0, z);
      m.mesh.rotation.y = yaw;
    };
    const hips = [0, 0, 0],
      mixed = new Float32Array(88);
    let bx = 0,
      by = 0,
      bz = 0;
    // one moment of the replay, between two kept pictures
    function past(p, dt) {
      const i = Math.floor(p.i),
        u = p.i - i,
        a = V.rec[i],
        b = V.rec[Math.min(i + 1, V.rec.length - 1)],
        mix = k => a[k] + (b[k] - a[k]) * u;
      ball.to((bx = mix(0)), (by = mix(1)), (bz = mix(2)), dt);
      for (let n = 0; n < 23; n++) {
        const o = 3 + n * W;
        V.men[n].mesh.visible = !G.all[n].off;
        for (let k = 0; k < 3; k++) hips[k] = mix(o + 3 + k);
        for (let k = 0; k < 88; k += 4) {
          const A = o + 6 + k,
            s = a[A] * b[A] + a[A + 1] * b[A + 1] + a[A + 2] * b[A + 2] + a[A + 3] * b[A + 3] < 0 ? -u : u;
          let l = 0;
          for (let j = 0; j < 4; j++) l += (mixed[k + j] = a[A + j] * (1 - u) + b[A + j] * s) ** 2;
          for (let j = 0; j < 4; j++) mixed[k + j] /= Math.sqrt(l);
        }
        wear(V.men[n], mix(o), mix(o + 1), a[o + 2] + near0(b[o + 2] - a[o + 2]) * u, hips, mixed);
      }
    }
    function present(dt) {
      ball.to((bx = G.B.x), (by = G.B.y), (bz = G.B.z), dt);
      G.all.forEach((p, n) => {
        V.men[n].mesh.visible = !p.off;
        wear(V.men[n], p.M.x, p.M.z, p.M.yaw, p.M.h, p.M.q);
      });
      V.card.visible = !!G.cardup;
      if (!G.cardup) return;
      const j = MO.joint(G.ref.M, 13);
      V.card.material.color.set(G.cardup == 'red' ? '#d8232a' : '#f5d21c').convertSRGBToLinear();
      V.card.position.set(j[0], j[1] + 0.14, j[2]);
      V.card.rotation.y = near0(G.ref.M.yaw) * 0.45; // half to the man, half to the camera
    }
    // ---- what the faces show: mood = shout, smile, sad, eyes shut, each from 0 to a little over 1
    let clock = 0;
    function feel(dt) {
      clock += dt;
      const party = !G.rp && G.star && (G.view == 'party' || G.view == 'hero'),
        glad = party ? G.star.s : G.done && G.sc[0] != G.sc[1] ? (G.sc[0] > G.sc[1] ? 0 : 1) : -1,
        w = 1 - Math.exp(-dt * 7);
      G.all.forEach((p, n) => {
        const {own, u} = V.men[n],
          mood = u.mood.value,
          wave = Math.sin(clock * (2.1 + own * 1.3) + own * 40);
        let shout = 0,
          smile = 0,
          sad = 0;
        if (n < 22 && glad == p.s) {
          shout = (party ? 0.78 : 0.3) + 0.3 * wave;
          smile = 1;
        } else if ((n < 22 && glad >= 0) || (G.view == 'near' && p === G.star)) sad = 1.15;
        else if (G.rp || H(p.M.vx, p.M.vz) > 5) shout = 0.24 + 0.1 * wave; // out of breath
        mood.x += (shout - mood.x) * w;
        mood.y += (smile - mood.y) * w;
        mood.z += (sad - mood.z) * w;
        mood.w = (clock * 0.27 + own) % 1 > 0.965 ? 1 : 0.12 * smile;
      });
    }
    V.pose = dt => {
      if (G.rp && (G.rp.i += dt * 30 * 0.52) >= G.rp.e) {
        G.rp = null;
        G.snap = true;
      }
      if (G.rp) past(G.rp, dt);
      else present(dt);
      feel(dt);
      V.men.forEach((m, n) => shade.man(n, m.mesh.position.x, m.mesh.position.z, m.mesh.visible));
      shade.ball(bx, by, bz);
      shade.done();
      for (let k = 0; k < 2; k++) {
        if (G.rp) {
          // in the replay the net moves again when the ball gets there
          if (k == (G.rp.shot.a > 0 ? 0 : 1) && Math.abs(bx) > 53.7 && !G.rp.hit) {
            G.rp.hit = 1;
            nets[k].hit = {y: cl(by, 0.3, 2.2), z: bz, t: 0, a: 0.75};
          }
        } else if (G.nets[k]) {
          nets[k].hit = {...G.nets[k]};
          G.nets[k] = null;
        }
        nets[k].step(G.rp ? dt * 0.52 : dt);
      }
      corners.step(G.time + (G.rp ? G.rp.i / 30 : 0));
      V.crowd.step(dt);
    };

    // where a man looks on average during the next three seconds of his movement, seen from the way his body stands
    function gaze(M) {
      const look = m => {
        const h = MO.joint(m, 5),
          f = MO.joint(m, 5, [0, 0, 1]);
        return Math.atan2(f[0] - h[0], f[2] - h[2]);
      };
      if (!M.act) return near0(look(M) - M.yaw);
      const {a, l} = M.act.e,
        m = {q: new Float32Array(88), h: new Float32Array(3), x: 0, z: 0, yaw: 0};
      let sum = 0;
      for (let i = 1; i < 10; i++) {
        MO.pose(a + Math.min(l - 2, i * 10), M.act.mir, a + l - 1, m.q, m.h);
        sum += look(m) / 9;
      }
      return sum;
    }

    // ---- cameras. Each says where it stands (P), where it looks (L) and how many metres the picture shows from left to right (wide)
    const SHOT = {
      tv(a, x, z, out) {
        const n = cl((Math.abs(x.now) - 24) / 16, 0, 1),
          at = cl(x.next, -46, 46);
        return {
          P: [at * 0.86, 17.5, 55 + z * 0.3],
          L: [at - Math.sign(at) * n * 1.5, 0.2 + by * 0.12, z > 0 ? z * 0.86 - 2.6 : Math.max(z * 0.52 - 2.6, -15)],
          wide: (11 + 16 * a) * (1 - 0.1 * n),
          slow: 2,
          fast: 2.2
        };
      },
      close(a, x, z) {
        const at = cl(x.soon, -49, 49);
        return {P: [at * 0.93, 9.6, z * 0.82 + 33], L: [at, 0.9 + by * 0.15, Math.max(z - 2.2, -26)], wide: 7 + 9.4 * a};
      },
      // one man, for a card or an injury. The lens closes in on him and the referee when the card goes up
      man(a) {
        const f = G.star.M;
        if (!G.cardup) return {P: [f.x * 0.94 + 2, 3.4, f.z + 15], L: [f.x, 1, f.z], wide: 3.4 + 3.4 * a};
        return {P: [f.x * 0.94 + 2, 2.6, f.z + 13], L: [f.x + (G.ref.M.x - f.x) * 0.45, 1.3, f.z], wide: 1.6 + 1.9 * a};
      },
      // the scorer from close to the ground, the stands and the lights behind him
      party(a, x, z, dt) {
        const M = G.star.M,
          d = H(M.vx, M.vz) > 1 ? Math.atan2(M.vx, M.vz) : M.yaw;
        V.pd = V.pd == null || G.snap ? d : V.pd + near0(d - V.pd) * Math.min(1, dt * 1.2);
        const e = V.pd + 0.42;
        return {
          P: [cl(M.x + Math.sin(e) * 6.4, -56.4, 56.4), 1.15, cl(M.z + Math.cos(e) * 6.4, -37.6, 60)],
          L: [M.x, 1.56, M.z],
          wide: 2.4 + 3.1 * a,
          slow: 3.2,
          fast: 4
        };
      },
      // a cut to his face while he cheers: half from the front of where he looks during this cheer, on a side where nobody stands in the way
      hero(a, x, z, dt) {
        const M = G.star.M,
          [hx, hy, hz] = MO.joint(M, 5, [0, 0.08, 0.02]),
          far = 2.5;
        if (V.last != 'hero') V.turn = M.yaw + gaze(M);
        const free = k => {
          const dx = Math.sin(V.turn + k),
            dz = Math.cos(V.turn + k);
          return G.all.every(p => {
            const px = p.M.x - hx,
              pz = p.M.z - hz,
              along = px * dx + pz * dz;
            return p === G.star || p.off || along < 0 || along > far + 0.6 || Math.abs(px * dz - pz * dx) > 0.5;
          });
        };
        const s = near0(M.yaw - V.turn) < 0 ? -1 : 1; // rather the side that also shows his chest
        if (V.last != 'hero' || !free(V.goal)) V.goal = [0.35 * s, 0, 0.7 * s, -0.35 * s, 1.1 * s, -0.7 * s, -1.1 * s].find(free) || 0.35 * s;
        V.side = V.last != 'hero' ? V.goal : V.side + (V.goal - V.side) * (1 - Math.exp(-dt * 3));
        const e = V.turn + V.side + Math.sin(clock * 0.5) * 0.07;
        return {P: [hx + Math.sin(e) * far, hy - 0.06, hz + Math.cos(e) * far], L: [hx, hy - 0.17, hz], wide: 0.45 + a, slow: 7, fast: 7};
      },
      // low behind the flag, just inside the light boards: the taker near, the box in front of him
      corner(a) {
        const A = G.A(G.own),
          g = Math.sign(G.star.M.z);
        return {P: [A * 56.35, 1.9, g * 38.2], L: [A * 43.8, -2.8, g * 8], wide: 22 + 11 * a};
      },
      replay(a) {
        const s = G.rp.shot,
          g = s.a * 52.5,
          away = Math.abs(g - bx),
          c = Math.sign(s.z || 1);
        if (G.rp.cam == 'behind')
          return {P: [s.a * 58.1, 3.5, -c * 6.8], L: [g - s.a * cl(away * 0.75, 0, 18), 0.9 + by * 0.25, cl(bz * 0.8, -10, 10)], wide: 8 + 7 * a, fast: 6};
        return {P: [s.a * 55.2, 5.2, -c * 15.5], L: [g - s.a * cl(away * 0.62, 0, 13), 0.7 + by * 0.2, cl(bz * 0.72 - c * 0.6, -7.5, 7.5)], wide: 7 + 6.5 * a, fast: 6};
      }
    };
    const LOW = ['party', 'corner'],
      CUT = ['party', 'hero', 'corner', 'man', 'replay'];
    V.shoot = dt => {
      const a = V.w / V.h || 1.3,
        free = G.B.st == 'free' && !G.rp && !G.look,
        eye = G.look && !G.rp ? G.look : {x: bx, z: bz},
        ahead = t => eye.x + (free ? cl(G.B.vx * t, -6, 6) : 0);
      const m = G.rp
        ? 'replay'
        : ['party', 'hero', 'corner'].includes(G.view) && G.star
          ? G.view
          : G.view == 'near' && G.star
            ? 'man'
            : V.mode == 'near'
              ? 'close'
              : 'tv';
      const {P, L, wide, slow = 2.4, fast = 2.6} = SHOT[m](a, {now: eye.x, soon: ahead(0.3), next: ahead(0.42)}, eye.z, dt);
      ball.m.scale.setScalar(m == 'tv' ? 1.5 : m == 'corner' || m == 'close' ? 1.25 : 1);
      const F = Math.min(66, (Math.atan(wide / a / 2 / H(P[0] - L[0], P[1] - L[1], P[2] - L[2])) * 360) / PI) / V.zoom,
        jump = V.last && V.last != m && (CUT.includes(m) || CUT.includes(V.last));
      V.last = m;
      if (G.snap || jump) {
        cam.p = P.slice();
        cam.t = L.slice();
        cam.f = F;
        G.snap = false;
      } else {
        const u = 1 - Math.exp(-dt * slow),
          w = 1 - Math.exp(-dt * fast);
        for (let i = 0; i < 3; i++) {
          cam.p[i] += (P[i] - cam.p[i]) * u;
          cam.t[i] += (L[i] - cam.t[i]) * w;
        }
        cam.f += (F - cam.f) * u;
      }
      let p = cam.p,
        t = cam.t,
        f = cam.f;
      // the flight over the whole ground: far = 1 under the roof, 0 at the camera's own place. The page starts it before the first match, and every match ends with it. calm = never, for a phone set to little movement
      if (G.done) V.rest += dt;
      V.far = V.rest > WAIT && !V.calm ? Math.min(1, V.far + dt / UP) : Math.max(0, V.far - dt / DOWN);
      if (V.far > 0) {
        const e = 1 - V.far * V.far * (3 - 2 * V.far),
          go = (x, y) => x + (y - x) * e;
        p = [go(47, p[0]), go(27, p[1]) - Math.sin(e * PI) * 5, go(30, p[2])];
        t = [go(-24, t[0]), go(12, t[1]), go(-30, t[2])];
        f = go(a > 1.5 ? 44 : 56, f);
      }
      // close to a face the ground behind him sinks into the haze
      const deep = m == 'hero' ? 1 : m == 'party' ? 0.35 : 0;
      S.fog.near = 45 - 38 * deep;
      S.fog.far = 290 - 120 * deep;
      V.crowd.soft(deep * 1.8);
      C.position.set(...p);
      C.lookAt(...t);
      C.fov = f;
      C.updateProjectionMatrix();
      V.crowd.from(C.position);
      lit.at(t[0], t[2] - (m == 'tv' ? 2 : 0), cl(H(p[0] - t[0], p[1] - t[1], p[2] - t[2]) * Math.tan((f * PI) / 360) * a * 1.2 + 3, 9, 30));
      const d = H(t[0] - p[0], t[2] - p[2]) || 1; // the standing blades fill the ground in front of a low camera
      blades.show(V.lush && LOW.includes(m) && p[1] < 3, p[0] + ((t[0] - p[0]) / d) * 6, p[2] + ((t[2] - p[2]) / d) * 6);
      // the ring under the man on the ball
      const man = !G.rp && G.view == 'tv' && G.mode == 'play' && G.B.p,
        g = V.ring;
      if (man) {
        g.position.set(man.M.x, 0.02, man.M.z);
        if (V.ringS !== man.s) {
          V.ringS = man.s;
          g.material.color.set(V.ink[man.s]).convertSRGBToLinear();
        }
      }
      g.material.opacity += ((man ? 0.85 : 0) - g.material.opacity) * Math.min(1, dt * 10);
      g.visible = g.material.opacity > 0.03;
    };
    // everything is drawn once before the match, also what only a goal brings, so that nothing stutters later
    V.warm = () => R.compile(S, C);
    V.draw = () => R.render(S, C);
    return V;
  }
  return {make, DOWN};
})();
if (typeof module != 'undefined') module.exports = VIEW;

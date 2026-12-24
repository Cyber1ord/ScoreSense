// The ground on a match night: the grass, the goals with nets that move, the stands full of people, the light boards, the floodlights, the sky and the ball.
// Nothing here knows the match. view.js says where the camera is and which side has scored.
var ST = (function () {
  const T = THREE,
    PI = Math.PI,
    H = Math.hypot;
  const cl = (v, a, b) => (v < a ? a : v > b ? b : v);
  // dice of its own: the ground must never change how a match goes
  let seed = 20;
  const dice = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const rn = (a, b) => a + dice() * (b - a);
  const ink = c => new T.Color(c).convertSRGBToLinear();

  // ---- pictures: three from files, the rest painted here
  const PIC = {};
  const img = u =>
    new Promise((yes, no) => {
      const i = new Image();
      i.onload = () => yes(i);
      i.onerror = () => no(new Error('missing ' + u));
      i.src = u;
    });
  async function load(src) {
    await Promise.all(Object.keys(src).map(async k => (PIC[k] = await img(src[k]))));
  }
  // o: once = shown once and not repeated, plain = numbers and not colours, sharp = how well it holds when seen flat
  function skin(source, o = {}) {
    const t = new T.Texture(source);
    if (!o.once) t.wrapS = t.wrapT = T.RepeatWrapping;
    if (!o.plain) t.encoding = T.sRGBEncoding;
    t.anisotropy = o.sharp || 4;
    t.needsUpdate = true;
    return t;
  }
  function paint(w, h, draw, o) {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    draw(c.getContext('2d'), w, h);
    return skin(c, o);
  }
  // soft random patches in three sizes (red large, green middle, blue small) that fit together at the edges
  function clouds() {
    const n = 256,
      out = new Uint8Array(n * n * 4).fill(255),
      ease = v => v * v * (3 - 2 * v);
    [
      [4, 9],
      [13, 29],
      [61, 128]
    ].forEach((sizes, ch) =>
      sizes.forEach((cells, k) => {
        const g = Float32Array.from({length: cells * cells}, dice),
          at = (x, y) => g[(y % cells) * cells + (x % cells)];
        for (let y = 0, i = ch; y < n; y++)
          for (let x = 0; x < n; x++, i += 4) {
            const fx = (x * cells) / n,
              fy = (y * cells) / n,
              ix = Math.floor(fx),
              iy = Math.floor(fy),
              u = ease(fx - ix),
              v = ease(fy - iy);
            const a = (at(ix, iy) * (1 - u) + at(ix + 1, iy) * u) * (1 - v) + (at(ix, iy + 1) * (1 - u) + at(ix + 1, iy + 1) * u) * v;
            out[i] = k ? out[i] * 0.62 + a * 255 * 0.38 : a * 255;
          }
      })
    );
    const t = new T.DataTexture(out, n, n, T.RGBAFormat);
    t.wrapS = t.wrapT = T.RepeatWrapping;
    t.magFilter = T.LinearFilter;
    t.minFilter = T.LinearMipmapLinearFilter;
    t.generateMipmaps = true;
    t.needsUpdate = true;
    return t;
  }

  // ---- the grass. The same words describe it for the flat pitch and for the blades that stand up near a low camera
  const TURF = `
uniform sampler2D blots;
float line(float d, float w) { return clamp((.062 - abs(d)) / w + .5, 0., 1.) * min(1., .13 / w + .22); }
float band(float x) { return clamp((.25 - abs(fract(x) - .5)) * 44., -1., 1.); }
// the white lines: 1 on the paint, 0 beside it. w = metres to the next dot of the picture
float lines(vec2 p, vec2 w) {
  vec2 q = abs(p), m = vec2(q.x - 41.5, q.y), c = q - vec2(52.5, 34.);
  float inx = step(q.x, 52.56), iny = step(q.y, 34.06), r = length(p) + 1e-3, a = length(m) + 1e-3, k = length(c) + 1e-3, L = 0.;
  L = max(L, line(q.x - 52.5, w.x) * iny); L = max(L, line(q.y - 34., w.y) * inx); L = max(L, line(p.x, w.x) * iny);
  L = max(L, line(r - 9.15, dot(q, w) / r)); L = max(L, step(r, .16));
  L = max(L, line(q.x - 36., w.x) * step(q.y, 20.2)); L = max(L, line(q.y - 20.15, w.y) * step(36., q.x) * inx);
  L = max(L, line(q.x - 47., w.x) * step(q.y, 9.2)); L = max(L, line(q.y - 9.15, w.y) * step(47., q.x) * inx);
  L = max(L, line(a - 9.15, dot(abs(m), w) / a) * step(q.x, 36.)); L = max(L, step(a, .14));
  return max(L, line(k - 1., dot(abs(c), w) / k) * inx * iny);
}
// b = how light the blade at this point is, .5 on average. fine = small patches
vec3 turf(vec2 p, vec3 b, vec4 fine, vec2 w) {
  vec4 wide = texture2D(blots, p * .0173);
  vec2 q = abs(p), s = p * vec2(.86, 1.12);
  vec3 e = normalize(vec3(p.x, 0., p.y) - cameraPosition);
  // mown in bands. Where the blades lean away from the eye the grass looks light, where they lean towards it dark
  float mown = band(p.x / 10.5 + .25 + (fine.g - .5) * .07) * (.035 - .16 * e.z) + band(p.y / 11.33 + .75 + (fine.r - .5) * .07) * (.022 + .12 * e.x);
  vec3 g = mix(vec3(.021, .066, .011), vec3(.040, .092, .016), clamp(wide.r * 1.5 - .25 + (fine.r - .5) * .7, 0., 1.));
  g *= (1. + mown) * (.86 + .28 * wide.g) * (.90 + .20 * fine.b);
  // tired grass in front of the goals, at the kick-off spot and where the linesmen run
  float worn = max(max(1. - length((q - vec2(50.2, 0.)) * vec2(.26, .15)), .68 - length(p) * .30), .42 - abs(q.y - 35.1) * .8);
  worn = smoothstep(.42, 1.05, worn + (fine.g - .5) * .9 + (fine.b - .5) * .5) * .55;
  g = mix(g, vec3(.075, .070, .030), worn) * (.22 + 1.56 * b);
  g = mix(g, vec3(.60, .64, .61) * (.50 + b.g), lines(p, w) * (.93 - .35 * smoothstep(.55, .95, fine.b) - worn * .4));
  // seen flat, grass shines: the tips catch the floodlights
  float low = 1. - abs(e.y); low *= low;
  g += low * low * vec3(.012, .020, .011) * (.3 + 1.4 * b.g);
  return g * (1.10 - min(dot(s, s) * .00008, .30));
}`;
  let U = null; // what the grass, the blades and the people share

  function pitch(S) {
    U = {
      blades: {value: skin(PIC.grass, {plain: true})},
      blots: {value: clouds()},
      time: {value: 0},
      joy: {value: new T.Vector2()},
      span: {value: new T.Vector2(45, 290)},
      soft: {value: 0}
    };
    const m = new T.MeshLambertMaterial({color: '#ffffff'});
    m.extensions = {derivatives: true};
    m.onBeforeCompile = s => {
      Object.assign(s.uniforms, U);
      s.vertexShader = s.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec2 vP;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvP = (modelMatrix * vec4(position, 1.)).xz;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec2 vP;\nuniform sampler2D blades;\n${TURF}`).replace(
        '#include <map_fragment>',
        `
vec2 p = vP, q = abs(vP);
vec4 fine = texture2D(blots, p * .121 + .4);
vec3 b = texture2D(blades, p * .93).rgb * .62 + texture2D(blades, vec2(p.y, -p.x) * .37 + .31).rgb * .38;
vec3 g = turf(p, b, fine, max(fwidth(p), 1e-4));
// light from the boards on the grass beside them, and the dark way behind them
float edge = min(min(38.6 - q.y, 57.2 - q.x), (92.8 - q.x - q.y) * .71);
g += vec3(.007, .026, .014) * exp(-max(edge, 0.) * .85);
diffuseColor.rgb *= mix(g, vec3(.019, .023, .028) * (.88 + .24 * fine.b), smoothstep(.0, -.12, edge));`
      );
    };
    const g = new T.Mesh(new T.PlaneGeometry(172, 132), m);
    g.rotation.x = -PI / 2;
    g.receiveShadow = true;
    S.add(g);
  }

  // blades that stand up, for the pictures taken close to the ground. They fill a square that moves with the camera
  function tufts(S) {
    const N = 13000,
      W = 10,
      g = new T.InstancedBufferGeometry(),
      a = new Float32Array(N * 4),
      f = v => v.toFixed(2);
    g.setAttribute('position', new T.Float32BufferAttribute([-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0], 3));
    g.setAttribute('normal', new T.Float32BufferAttribute([0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0], 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    for (let i = 0; i < N; i++) a.set([dice() * W, dice() * W, dice() * 1.57 - 0.78, dice()], i * 4);
    g.setAttribute('tuft', new T.InstancedBufferAttribute(a, 4));
    g.instanceCount = N;
    const m = new T.MeshLambertMaterial({color: '#ffffff', alphaTest: 0.35}),
      mid = {value: new T.Vector2()},
      pic = {value: skin(PIC.tuft, {plain: true, once: true})};
    m.alphaToCoverage = true;
    m.onBeforeCompile = s => {
      Object.assign(s.uniforms, U, {mid, pic});
      const carry = 'varying vec3 vG; varying vec2 vT; varying float vUp, vSun;';
      s.vertexShader = s.vertexShader
        .replace('#include <common>', `#include <common>\nattribute vec4 tuft; uniform vec2 mid; ${carry}\n${TURF}`)
        .replace(
          '#include <begin_vertex>',
          `
vec2 root = mod(tuft.xy - mid, ${f(W)}) - ${f(W / 2)}, at = root + mid;
float tall = (.022 + .016 * tuft.w) * smoothstep(${f(W / 2)}, ${f(W / 2 - 2.5)}, max(abs(root.x), abs(root.y))) * step(abs(at.x), 57.) * step(abs(at.y), 38.4) * step(abs(at.x) + abs(at.y), 92.6);
vec2 way = mat2(cos(tuft.z), sin(tuft.z), -sin(tuft.z), cos(tuft.z)) * normalize(vec2(viewMatrix[0][0], viewMatrix[2][0])) * position.x * .055;
vec3 transformed = vec3(at.x + way.x, position.y * tall - step(tall, .005), at.y + way.y);
vG = turf(at, vec3(.5), texture2D(blots, at * .121 + .4), vec2(.03)); vUp = position.y; vT = vec2((floor(tuft.w * 7.99) + position.x * .49 + .5) / 8., position.y * .97);`
        )
        .replace(
          '#include <fog_vertex>',
          `#include <fog_vertex>
// one look into the shadow map per blade is enough
vSun = 1.;
#ifdef USE_SHADOWMAP
vec3 c = vDirectionalShadowCoord[0].xyz / vDirectionalShadowCoord[0].w;
if (receiveShadow && max(abs(c.x - .5), abs(c.y - .5)) < .5) vSun = step(c.z - .0012, dot(texture2D(directionalShadowMap[0], c.xy), vec4(1. / 16777216., 1. / 65536., 1. / 256., 1.) * (255. / 256.)));
#endif`
        )
        .replace(
          'void main() {',
          `#ifdef USE_SHADOWMAP
uniform sampler2D directionalShadowMap[NUM_DIR_LIGHT_SHADOWS];
#endif
void main() {`
        );
      s.fragmentShader = s.fragmentShader
        .replace('#include <common>', '#include <common>\nuniform sampler2D pic; ' + carry)
        .replace('#include <map_fragment>', 'vec4 t = texture2D(pic, vT); diffuseColor = vec4(vG * (2.05 * t.g) * (.84 + .36 * vUp), t.a);')
        .replace('getShadowMask()', 'vSun');
    };
    const o = new T.Mesh(g, m);
    o.frustumCulled = false;
    o.receiveShadow = true;
    o.renderOrder = -1; // before the pitch, which is then not painted where blades stand
    S.add(o);
    return {
      show(on, x, z) {
        o.visible = on;
        if (on) mid.value.set(x, z);
      }
    };
  }

  // ---- the goals
  function goal(S, side) {
    const G = new T.Group(),
      white = new T.MeshPhongMaterial({color: '#f6f6f6', specular: '#666666', shininess: 40}),
      grey = new T.MeshLambertMaterial({color: '#6c7478'});
    G.position.x = side * 52.5;
    S.add(G);
    const pole = (m, r, x0, y0, z0, x1, y1, z1) => {
      const a = new T.Vector3(x0, y0, z0),
        b = new T.Vector3(x1, y1, z1),
        o = new T.Mesh(new T.CylinderGeometry(r, r, a.distanceTo(b), 14), m);
      o.position.copy(a).add(b).multiplyScalar(0.5);
      o.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), b.sub(a).normalize());
      o.castShadow = true;
      G.add(o);
    };
    const deep = 2,
      far = side * 2.9;
    for (const z of [-3.72, 3.72]) {
      pole(white, 0.06, 0, 0, z, 0, 2.5, z);
      pole(white, 0.025, 0, 0.03, z, side * deep, 0.03, z);
      pole(grey, 0.022, far, 0, z * 1.06, far, 2.75, z * 1.06); // the poles that hold the net up
      pole(grey, 0.01, far, 2.72, z * 1.06, side * (deep - 0.55), 2.5, z * 0.985);
    }
    pole(white, 0.06, 0, 2.5, -3.78, 0, 2.5, 3.78);
    pole(white, 0.025, side * deep, 0.03, -3.72, side * deep, 0.03, 3.72);
    // a honeycomb: this piece of net, 21 by 12 centimetres, fits together at all its edges
    const net = paint(
      128,
      64,
      (x, w, h) => {
        x.clearRect(0, 0, w, h);
        x.strokeStyle = 'rgba(255,255,255,.96)';
        x.lineWidth = 5;
        x.lineJoin = 'round';
        for (const [ox, oy] of [
          [0, 0],
          [w, 0],
          [0, h],
          [w, h],
          [w / 2, h / 2]
        ]) {
          x.beginPath();
          for (const [a, b] of [
            [-1, 0],
            [-0.5, -1],
            [0.5, -1],
            [1, 0],
            [0.5, 1],
            [-0.5, 1]
          ])
            x.lineTo(ox + (a * w) / 3, oy + (b * h) / 2);
          x.closePath();
          x.stroke();
        }
      },
      {sharp: 8}
    );
    const sheet = (w, h, nx, ny, bend, rx, ry) => {
      const g = new T.PlaneGeometry(w, h, nx, ny),
        t = net.clone(),
        p = g.attributes.position;
      t.needsUpdate = true;
      t.repeat.set((rx || w) / 0.21, (ry || h) / 0.12);
      for (let i = 0; i < p.count; i++) p.setXYZ(i, ...bend(p.getX(i), p.getY(i)));
      const o = new T.Mesh(g, new T.MeshBasicMaterial({map: t, color: '#dfe7ea', transparent: true, side: T.DoubleSide, depthWrite: false, opacity: 0.72}));
      G.add(o);
      return o;
    };
    // back, roof and sides as one bendable sheet each
    const back = sheet(7.44, 2.5, 28, 10, (a, b) => [side * (deep - 0.55 * (b / 2.5 + 0.5) ** 2), b + 1.25, a]);
    sheet(7.44, 1.5, 20, 5, (a, b) => [side * (deep - 0.55) * (b / 1.5 + 0.5), 2.5 - 0.1 * Math.sin((b / 1.5 + 0.5) * PI), a]);
    for (const s of [-1, 1]) sheet(1, 1, 5, 8, (a, b) => [side * (a + 0.5) * (deep - 0.55 * (b + 0.5) ** 2), (b + 0.5) * 2.5, s * 3.72], 2, 2.5);
    const still = back.geometry.attributes.position.array.slice();
    return {
      hit: null,
      // the ball in the net: a dent that swings out and dies away
      step(dt) {
        const h = this.hit,
          p = back.geometry.attributes.position;
        if (!h) return;
        h.t += dt;
        const a = h.a * Math.exp(-h.t * 2.6) * (0.35 + 0.65 * Math.cos(h.t * 13) * Math.exp(-h.t * 2));
        for (let i = 0; i < p.count; i++) {
          const y = still[i * 3 + 1],
            z = still[i * 3 + 2],
            e = Math.exp(-((y - h.y) ** 2 / 0.9 + (z - h.z) ** 2 / 2.2)) * Math.min(1, y / 0.5 + 0.35);
          p.setX(i, still[i * 3] + side * a * e);
        }
        p.needsUpdate = true;
        if (h.t > 2.6) this.hit = null;
      }
    };
  }

  // ---- the stands run around the pitch along one line: four straight sides joined by four round corners, clockwise from the far side.
  // at(u, d) = the place at u (0 to 1) along a part and d metres behind the front wall: x, z and the way out of the ground there
  const LX = 58.7,
    LZ = 39.9,
    ROUND = 9,
    PART = [];
  [
    [0, -1],
    [1, 0],
    [0, 1],
    [-1, 0]
  ].forEach(([ox, oz]) => {
    const far = ox ? LX : LZ,
      half = (ox ? LZ : LX) - ROUND,
      ax = -oz,
      az = ox;
    PART.push({long: () => 2 * half, at: (u, d) => [ox * (far + d) + ax * (u - 0.5) * 2 * half, oz * (far + d) + az * (u - 0.5) * 2 * half, ox, oz]});
    PART.push({
      round: true,
      long: d => ((ROUND + d) * PI) / 2,
      at(u, d) {
        const c = Math.cos((u * PI) / 2),
          s = Math.sin((u * PI) / 2),
          nx = ox * c + ax * s,
          nz = oz * c + az * s;
        return [ox * (far - ROUND) + ax * half + nx * (ROUND + d), oz * (far - ROUND) + az * half + nz * (ROUND + d), nx, nz];
      }
    });
  });
  // two tiers of 17 rows. light = how much of the floodlight the first and the last row get, way = the rows a way out goes through
  const TIER = [
    {d: 0.5, y: 1.7, rows: 17, deep: 0.86, up: 0.52, light: [0.86, 0.5], way: [6, 10]},
    {d: 15.5, y: 14.5, rows: 17, deep: 0.86, up: 0.74, light: [0.6, 0.26], way: [3, 6]}
  ];
  const lit = (t, row) => t.light[0] + (t.light[1] - t.light[0]) * (row / t.rows);
  // the middle of every flight of stairs, in metres along a row
  function stairs(p, t, row) {
    const L = p.long(t.d + row * t.deep),
      n = p.round ? (t.d > 9 ? 4 : 2) : Math.round(L / 12.4),
      all = Array.from({length: n + 1}, (_, i) => (i * L) / n);
    return p.round ? all.slice(1, -1) : all.map(m => cl(m, 0.62, L - 0.62));
  }

  // many flat pieces in one mesh
  function pieces() {
    const P = [],
      V = [],
      K = [],
      I = [];
    return {
      // corners as someone on the pitch sees them: bottom left, bottom right, top right, top left. low and high = how bright the lower and the upper edge is
      add(a, b, c, d, u0, u1, v0, v1, low, high) {
        const i = P.length / 3;
        P.push(...a, ...b, ...c, ...d);
        V.push(u0, v0, u1, v0, u1, v1, u0, v1);
        for (const s of [low, low, high, high]) K.push(...(s.length ? s : [s * 0.96, s, s * 1.06]));
        I.push(i, i + 1, i + 2, i, i + 2, i + 3);
      },
      // a strip along the whole ring, from (d0, y0) at its lower edge to (d1, y1) at its upper edge
      ring(d0, y0, d1, y1, metres, v0, v1, low, high) {
        let run = 0;
        for (const p of PART) {
          const n = p.round ? 9 : 4,
            L = p.long(d0),
            at = (u, d, y) => [p.at(u, d)[0], y, p.at(u, d)[1]];
          for (let i = 0; i < n; i++) {
            const a = i / n,
              b = (i + 1) / n;
            this.add(at(a, d0, y0), at(b, d0, y0), at(b, d1, y1), at(a, d1, y1), (run + a * L) / metres, (run + b * L) / metres, v0, v1, low, high);
          }
          run += L;
        }
      },
      mesh(S, o) {
        const g = new T.BufferGeometry();
        g.setAttribute('position', new T.Float32BufferAttribute(P, 3));
        g.setAttribute('uv', new T.Float32BufferAttribute(V, 2));
        g.setAttribute('color', new T.Float32BufferAttribute(K, 3));
        g.setIndex(I);
        S.add(new T.Mesh(g, new T.MeshBasicMaterial({vertexColors: true, ...o})));
      }
    };
  }

  // ---- the people: one flat picture each, always turned to the camera. Sixteen men in six poses, photographed from our own figures.
  // seat = where he stands and how much light he gets, who = face, a number of his own from 0 to 1, colour of the clothes, side (2 = staff)
  function people(S, places, picture, dye, fog) {
    const look = new T.ShaderMaterial({
      uniforms: {map: {value: picture}, time: U.time, joy: U.joy, dye: {value: dye}, haze: {value: fog.color}, span: U.span, soft: U.soft},
      vertexShader: `
attribute vec4 seat, who; uniform float time; uniform vec2 joy, span; uniform vec3 dye[18]; varying vec3 vWear, vWool; varying vec2 vAt; varying float vHaze, vLight;
void main() {
  float c = who.y, glad = who.w > 1.5 ? 0. : who.w > .5 ? joy.y : joy.x, beat = time * (1.5 + c * .8) + c * 50., up = step(c * .86 + .03, glad), pose = 0.;
  if (up > .5) pose = 3. + step(.5, fract(beat * .9));                                                   // both arms in the air
  else if (who.w < 1.5 && fract(c * 7.31) < .13 + glad * .6) pose = 1. + step(.5, fract(beat * 2.1));    // he claps
  else if (who.w < 1.5 && fract(c * 13.7) < .03) pose = 5.;                                              // he holds up his scarf
  vec2 box = pose > 2.5 ? vec2(1.) : vec2(.70, .73), way = normalize(vec2(viewMatrix[0][0], viewMatrix[2][0]));
  float big = .95 + .12 * fract(c * 3.3), ax = position.x * box.x;
  vec3 at = seat.xyz;
  at.xz += way * (ax * 1.12 * big + sin(beat * .7) * .02);
  at.y += .70 + position.y * box.y * 1.68 * big + up * abs(sin(beat * 2.9)) * .26;
  vAt = vec2((who.x + .5 + ax) / 16., (11. - pose + position.y * box.y) / 12.);
  vec4 m = viewMatrix * vec4(at, 1.);
  float light = seat.w * (.74 + .28 * fract(c * 5.9)) * (1. + up * .12);
  vWear = dye[int(who.z + .5)] * light; vWool = dye[who.w > .5 ? 17 : 16] * light;
  vHaze = smoothstep(span.x, span.y, -m.z); gl_Position = projectionMatrix * m;
  vLight = light;
}`,
      fragmentShader: `
uniform sampler2D map; uniform vec3 haze; uniform float soft; varying vec3 vWear, vWool; varying vec2 vAt; varying float vHaze, vLight;
void main() {
  vec4 t = texture2D(map, vAt, soft); vec3 m = texture2D(map, vAt - vec2(0., .5), soft).rgb;
  float a = clamp((t.a - .45) / max(fwidth(t.a), 1e-3) + .5, 0., 1.);
  if (a < .3) discard;
  gl_FragColor = vec4(mix(t.rgb * mix(mix(vec3(vLight), vWear, m.r), vWool, m.g), haze, vHaze), a);
}`
    });
    look.alphaToCoverage = true;
    look.extensions.derivatives = true;
    return places.map(list => {
      const g = new T.InstancedBufferGeometry(),
        n = list.length,
        a = new Float32Array(n * 4),
        b = new Float32Array(n * 4),
        box = new T.Box3();
      // the front rows first: they hide most of the rows behind, and what is hidden is not painted. Every second man comes later, for a slow phone to leave out
      list.forEach(p => (p.turn = (dice() < 0.5 ? 0 : 100) + p[1]));
      list.sort((p, q) => p.turn - q.turn);
      list.forEach((p, i) => {
        a.set(p.slice(0, 4), i * 4);
        b.set(p.slice(4), i * 4);
        box.expandByPoint(new T.Vector3(p[0], p[1], p[2]));
      });
      g.setAttribute('position', new T.Float32BufferAttribute([-0.5, 0, 0, 0.5, 0, 0, 0.5, 1, 0, -0.5, 1, 0], 3));
      g.setIndex([0, 1, 2, 0, 2, 3]);
      g.setAttribute('seat', new T.InstancedBufferAttribute(a, 4));
      g.setAttribute('who', new T.InstancedBufferAttribute(b, 4));
      g.instanceCount = n;
      g.boundingSphere = box.expandByScalar(2.5).getBoundingSphere(new T.Sphere());
      const o = new T.Mesh(g, look);
      o.half = list.filter(p => p.turn < 90).length;
      S.add(o);
      return o;
    });
  }
  // big flags on poles, swung from side to side, faster when a goal is celebrated. spots = [x, y, z, light, side]
  function cloths(S, spots, dye, fog) {
    const g = new T.InstancedBufferGeometry(),
      sheet = new T.PlaneGeometry(1, 1, 8, 1).translate(0.5, 0.5, 0),
      n = spots.length,
      pack = (name, size, f) => g.setAttribute(name, new T.InstancedBufferAttribute(Float32Array.from(spots.flatMap(f)), size));
    g.setIndex(sheet.index);
    g.setAttribute('position', sheet.attributes.position);
    pack('seat', 4, p => p.slice(0, 4));
    pack('own', 2, p => [dice(), p[4]]);
    pack('one', 3, p => dye[p[4] * 4].toArray());
    pack('two', 3, p => dye[p[4] * 4 + 1].toArray());
    g.instanceCount = n;
    const o = new T.Mesh(
      g,
      new T.ShaderMaterial({
        side: T.DoubleSide,
        uniforms: {time: U.time, joy: U.joy, haze: {value: fog.color}, span: U.span, soft: U.soft},
        vertexShader: `
attribute vec4 seat; attribute vec2 own; attribute vec3 one, two; uniform float time; uniform vec2 joy, span; varying vec3 vOne, vTwo; varying vec2 vAt; varying float vLight, vHaze;
void main() {
  float glad = own.y > .5 ? joy.y : joy.x, t = time * (1.3 + own.x * .6) + own.x * 40., swing = sin(t) * (.40 + .25 * glad), x = position.x, wave = sin(x * 6.5 - time * 5.5 + own.x * 20.);
  vec2 up = vec2(sin(swing), cos(swing)), out_ = vec2(up.y, -up.x), at = up * (1.9 + position.y * 1.15) + out_ * x * 1.75 + vec2(0., wave * .13 * x - x * x * .22), way = normalize(vec2(viewMatrix[0][0], viewMatrix[2][0]));
  vec4 m = viewMatrix * vec4(seat.x + way.x * at.x, seat.y + .55 + at.y, seat.z + way.y * at.x, 1.);
  vOne = one; vTwo = two; vAt = position.xy; vHaze = smoothstep(span.x, span.y, -m.z);
  vLight = seat.w * (1.05 + .30 * cos(x * 6.5 - time * 5.5 + own.x * 20.) * min(1., x * 2.));
  gl_Position = projectionMatrix * m;
}`,
        fragmentShader: `
uniform vec3 haze; varying vec3 vOne, vTwo; varying vec2 vAt; varying float vLight, vHaze;
void main() { vec3 c = vAt.x < .025 ? vec3(.8) : mix(vOne, vTwo, step(.333, vAt.y) * step(vAt.y, .666)); gl_FragColor = vec4(mix(c * vLight, haze, vHaze), 1.); }`
      })
    );
    o.frustumCulled = false;
    S.add(o);
  }
  // where everybody stands. The visitors have the far right corner
  function fill() {
    const places = [...PART, 0].map(() => []);
    PART.forEach((p, k) => {
      for (const t of TIER)
        for (let r = 0; r < t.rows; r++) {
          const d = t.d + (r + 0.5) * t.deep,
            L = p.long(d),
            n = Math.floor(L / (t.d > 9 ? 0.64 : 0.56)),
            steps = stairs(p, t, r + 0.5),
            way = !p.round && r >= t.way[0] - 1 && r <= t.way[1];
          for (let i = 0; i < n; i++) {
            const m = ((i + 0.5 + (r % 2) * 0.35 + rn(-0.14, 0.14)) * L) / n;
            if (dice() < 0.045 || steps.some((g, j) => Math.abs(m - g) < (way && j % 2 && j < steps.length - 1 ? 1.75 : 0.82))) continue;
            const q = p.at(m / L, d),
              guest = k && q[0] > 45 && q[1] < 3,
              own = dice() < (guest ? 0.74 : 0.56);
            places[k].push([
              q[0],
              t.y + r * t.up,
              q[1],
              lit(t, r),
              Math.floor(dice() * 16),
              dice(),
              own ? (guest ? 4 : 0) + Math.floor(dice() * 4) : 8 + Math.floor(dice() * 7),
              guest ? 1 : 0
            ]);
          }
        }
    });
    // the last list: stewards in bright jackets, sitting behind the boards
    const steward = (x, z) => [x, -0.6, z, 0.95, Math.floor(dice() * 16), dice(), 15, 2];
    for (let i = -4; i <= 4; i++) places[8].push(steward(i * 12.4 + rn(-2, 2), -39.2));
    for (const s of [2, 6]) for (const z of [-19, -11, -6, 6, 11, 19]) places[8].push(steward((s == 2 ? 1 : -1) * 57.9, z + rn(-1, 1)));
    return places;
  }

  // sides = the two clubs with the colours of their supporters, names = [both names in full, both names short]
  function stands(S, sides, names, fog) {
    seed = 20;
    const home = sides[0].crowd,
      away = sides[1].crowd,
      trash = [];
    const keep = t => {
      trash.push(t);
      return t;
    };
    const on = c => {
      const q = new T.Color(c);
      return q.r * 0.3 + q.g * 0.59 + q.b * 0.11 > 0.55 ? '#10181a' : '#ffffff';
    }; // letters that can be read on this colour

    // --- seats, walls, stairs and ways out
    const seats = keep(
      paint(
        256,
        64,
        (x, w, h) => {
          x.fillStyle = '#23292d';
          x.fillRect(0, 0, w, h);
          x.fillStyle = '#343c41';
          x.fillRect(0, h * 0.8, w, h * 0.2); // the step
          const f = x.createLinearGradient(0, h * 0.1, 0, h * 0.8);
          f.addColorStop(0, '#ffffff');
          f.addColorStop(1, '#6b6b6b');
          for (let i = 0; i < 4; i++) {
            const at = [(i * w) / 4 + 5, h * 0.1, w / 4 - 10, h * 0.62];
            x.fillStyle = home[0];
            x.fillRect(...at);
            x.globalCompositeOperation = 'multiply';
            x.fillStyle = f;
            x.fillRect(...at);
            x.globalCompositeOperation = 'source-over';
          }
        },
        {sharp: 8}
      )
    );
    const bowl = pieces(),
      plain = pieces();
    for (const t of TIER) {
      const high = t.d > 9;
      bowl.ring(t.d, t.y, t.d + t.rows * t.deep, t.y + t.rows * t.up, 2.3, 0, t.rows, t.light[0] * 0.3, t.light[1] * 0.24);
      plain.ring(t.d - 0.06, high ? 13.5 : 0, t.d - 0.06, t.y + 0.86, 9, 0, 1, high ? 0.012 : 0.02, high ? 0.02 : 0.05); // the wall in front of the first row
      for (const p of PART) {
        const from = stairs(p, t, 0),
          to = stairs(p, t, t.rows);
        from.forEach((a, i) => {
          const at = (row, side) => {
            const d = t.d + row * t.deep,
              q = p.at((a + ((to[i] - a) * row) / t.rows + side) / p.long(d), d);
            return [q[0], t.y + row * t.up + 0.05, q[1]];
          };
          for (let k = 0; k < t.rows; k++) {
            // step by step: light on top, dark in front
            const s = lit(t, k) * 0.17;
            plain.add(at(k, -0.6), at(k, 0.6), at(k + 0.5, 0.6), at(k + 0.5, -0.6), 0, 1, 0, 1, s * 0.45, s * 0.45);
            plain.add(at(k + 0.5, -0.6), at(k + 0.5, 0.6), at(k + 1, 0.6), at(k + 1, -0.6), 0, 1, 0, 1, s, s);
          }
          if (p.round || i % 2 == 0 || i == from.length - 1) return;
          const y = t.y + t.way[0] * t.up,
            d = t.d + t.way[0] * t.deep,
            L = p.long(d),
            v = t.light[0],
            deep = (2.3 / t.up) * t.deep;
          const w = (side, h, more) => {
              const q = p.at((a + side) / L, d + more);
              return [q[0], y + h, q[1]];
            },
            wall = v * 0.028,
            dark = v * 0.004;
          plain.add(w(-1.5, -0.3, -0.1), w(1.5, -0.3, -0.1), w(1.5, 2.3, -0.1), w(-1.5, 2.3, -0.1), 0, 1, 0, 1, wall, wall);
          plain.add(w(-1.5, 2.3, -0.1), w(1.5, 2.3, -0.1), w(1.5, 2.3, deep), w(-1.5, 2.3, deep), 0, 1, 0, 1, wall * 1.6, wall);
          plain.add(w(-1.1, -0.2, -0.16), w(1.1, -0.2, -0.16), w(1.1, 2.05, -0.16), w(-1.1, 2.05, -0.16), 0, 1, 0, 1, dark, [0.055 * v, 0.042 * v, 0.024 * v]);
        });
      }
    }
    plain.ring(15.1, 10.5, 15.1, 10.9, 9, 0, 1, 0.012, 0.012);
    plain.ring(30.2, 27.1, 30.2, 32.6, 9, 0, 1, 0.01, 0.006);
    plain.ring(6, 30.5, 6, 31.7, 9, 0, 1, 0.1, 0.16); // the front edge of the roof
    bowl.mesh(S, {map: seats});

    // --- banners of the supporters along the front wall
    const cloth = keep(
      paint(
        2048,
        128,
        (x, w) => {
          x.textAlign = 'center';
          x.textBaseline = 'middle';
          [home, away].forEach((c, half) => {
            const y = half * 64,
              say = names[0][half].toUpperCase(),
              short = names[1][half];
            [
              [0, 300, 0, say],
              [312, 150, 1, ''],
              [474, 210, 1, short],
              [696, 330, 0, say],
              [1042, 130, 0, ''],
              [1184, 300, 1, say],
              [1500, 190, 0, short],
              [1702, 330, 0, say]
            ].forEach(([a, b, k, text], i) => {
              x.fillStyle = c[k];
              x.fillRect(a, y + 5 + (i % 3), b, 52);
              if (text) {
                x.fillStyle = on(c[k]);
                x.font = '700 38px Arial,sans-serif';
                x.fillText(text, a + b / 2, y + 33 + (i % 3), b - 24);
              } else
                for (let q = 0; q < 5; q++) {
                  x.fillStyle = c[q % 2];
                  x.fillRect(a + (q * b) / 5, y + 5 + (i % 3), b / 5, 52);
                }
            });
          });
          x.globalAlpha = 0.22; // folds
          x.fillStyle = '#000000';
          for (let i = 0; i < 90; i++) x.fillRect(dice() * w, 0, 3 + dice() * 7, 128);
          x.globalAlpha = 1;
        },
        {sharp: 8}
      )
    );
    const hung = pieces();
    PART.forEach((p, k) => {
      const n = p.round ? 6 : 4,
        L = p.long(0.36),
        v = k == 1 ? 0 : 0.5;
      for (let i = 0; i < n; i++) {
        const at = (u, y) => {
          const q = p.at(u, 0.36);
          return [q[0], y, q[1]];
        };
        hung.add(
          at(i / n, 1.22),
          at((i + 1) / n, 1.22),
          at((i + 1) / n, 2.4),
          at(i / n, 2.4),
          (i * L) / n / 38 + k * 0.31,
          ((i + 1) * L) / n / 38 + k * 0.31,
          v,
          v + 0.5,
          0.26,
          0.3
        );
      }
    });
    hung.mesh(S, {map: cloth, transparent: true});

    // --- the roof seen from below, with its beams
    const beams = keep(
      paint(
        256,
        256,
        (x, w, h) => {
          const stroke = (width, ...points) => {
            x.lineWidth = width;
            x.beginPath();
            points.forEach(p => x.lineTo(...p));
            x.stroke();
          };
          x.fillStyle = '#4c565e';
          x.fillRect(0, 0, w, h);
          x.strokeStyle = '#aab6be';
          stroke(7, [0, 0], [0, h]);
          stroke(7, [w, 0], [w, h]);
          for (let i = 0; i < 4; i++) stroke(3, [0, (i * h) / 4], [w, (i * h) / 4]);
          stroke(2, ...Array.from({length: 9}, (_, i) => [i % 2 ? w * 0.09 : 0, (i * h) / 8]));
        },
        {sharp: 8}
      )
    );
    const roof = pieces();
    roof.ring(30.2, 32.5, 6, 30.5, 9, 0, 1, 0.03, 0.2);
    roof.mesh(S, {map: beams});

    // --- glass boxes between the tiers, with people inside
    const rooms = keep(
      paint(
        1024,
        128,
        (x, w, h) => {
          x.fillStyle = '#0b0f12';
          x.fillRect(0, 0, w, h);
          [1, 0.8, 0.15, 1, 0.55, 1, 0.3, 0.9].forEach((light, i) => {
            const a = i * 128,
              f = x.createLinearGradient(0, 10, 0, h);
            f.addColorStop(0, `rgba(255,226,170,${light})`);
            f.addColorStop(1, `rgba(150,96,46,${light * 0.8})`);
            x.fillStyle = f;
            x.fillRect(a + 4, 12, 120, h - 24);
            x.fillStyle = 'rgba(12,10,9,.86)';
            for (let k = 0; k < 4; k++) {
              const c = a + 20 + k * 27 + ((i * 7 + k * 5) % 9),
                y = 58 + ((i * 5 + k * 11) % 14);
              x.beginPath();
              x.arc(c, y, 7, 0, 7);
              x.fill();
              x.fillRect(c - 11, y + 8, 22, 70);
            }
            x.fillStyle = '#12181c';
            x.fillRect(a + 62, 12, 3, h - 24);
          });
        },
        {sharp: 8}
      )
    );
    const glass = pieces();
    glass.ring(15.05, 10.9, 15.05, 13.5, 21, 0, 1, 0.3, 0.3);
    glass.mesh(S, {map: rooms});

    // --- light boards around the pitch and along the upper tier. The picture has four rows: the usual words, a goal of the home side, a goal of the visitors, the usual words again
    const led = keep(
      paint(
        2048,
        256,
        (x, w) => {
          const put = (s, c, y, max, colour) => {
            x.font = '700 40px Arial,sans-serif';
            x.fillStyle = colour;
            x.fillText(s, c, y + 2, max);
          };
          x.textAlign = 'center';
          x.textBaseline = 'middle';
          const usual = [
            ['ProofPick', '#0b3f2b', '#42f59a'],
            ['18+  Play responsibly', '#101a17', '#eaf4ee'],
            [names[0].join('  v  '), home[0], on(home[0])],
            ['Free football and basketball predictions', '#e9f3ee', '#0a3a28']
          ];
          for (const y of [0, 192])
            usual.forEach(([s, back, front], i) => {
              x.fillStyle = back;
              x.fillRect((i * w) / 4, y, w / 4, 64);
              put(s, ((i + 0.5) * w) / 4, y + 32, w / 4 - 40, front);
            });
          [home, away].forEach((c, side) => {
            for (let i = 0; i < 8; i++) {
              x.fillStyle = c[i % 2];
              x.fillRect((i * w) / 8, 64 + side * 64, w / 8, 64);
              put('GOAL!', ((i + 0.5) * w) / 8, 96 + side * 64, 200, on(c[i % 2]));
            }
          });
          x.fillStyle = 'rgba(0,0,0,.16)';
          for (let y = 0; y < 256; y += 4) x.fillRect(0, y, w, 1);
        },
        {sharp: 8}
      )
    );
    const boards = pieces(),
      corner = [
        [-54.2, -38.6],
        [54.2, -38.6],
        [57.2, -35.6],
        [57.2, 35.6],
        [54.2, 38.6],
        [-54.2, 38.6],
        [-57.2, 35.6],
        [-57.2, -35.6]
      ];
    corner.forEach((a, i) => {
      const b = corner[(i + 1) % 8],
        at = (p, y) => [p[0], y, p[1]];
      boards.add(at(a, 0.04), at(b, 0.04), at(b, 0.98), at(a, 0.98), 0, H(b[0] - a[0], b[1] - a[1]) / 40, 0.75, 1, 0.92, 0.92);
      const out = p => [p[0] * 1.0035, p[1] * 1.005];
      plain.add(at(a, 0.98), at(b, 0.98), at(out(b), 0.98), at(out(a), 0.98), 0, 1, 0, 1, 0.07, 0.07);
      plain.add(at(out(b), 0), at(out(a), 0), at(out(a), 0.98), at(out(b), 0.98), 0, 1, 0, 1, 0.022, 0.05);
    });
    boards.ring(14.95, 13.5, 14.95, 14.5, 43, 0.75, 1, 0.8, 0.8);
    boards.mesh(S, {map: led});
    plain.mesh(S, {});

    // --- a big screen in each of the two far corners
    const slate = document.createElement('canvas'),
      x = slate.getContext('2d'),
      screens = pieces();
    slate.width = 512;
    slate.height = 256;
    const shown = keep(skin(slate, {once: true}));
    for (const k of [1, 7]) {
      const [cx, cz, ox, oz] = PART[k].at(0.5, 9),
        at = (s, y, back) => [cx + ox * back - oz * s, y, cz + oz * back + ox * s];
      screens.add(at(-7.8, 21.8, 0.1), at(7.8, 21.8, 0.1), at(7.8, 30, 0.1), at(-7.8, 30, 0.1), 0.001, 0.002, 0.001, 0.002, 0.2, 0.2);
      screens.add(at(-7.4, 22.2, 0), at(7.4, 22.2, 0), at(7.4, 29.6, 0), at(-7.4, 29.6, 0), 0, 1, 0, 1, 1, 1);
    }
    screens.mesh(S, {map: shown});

    // --- the people
    const neutral = ['#15181c', '#1c2733', '#2f3a45', '#5a646c', '#8d9499', '#d4d6d4', '#4a3a2c', '#d8e62a'],
      pale = c => new T.Color(c).lerp(new T.Color('#ffffff'), 0.25);
    const wear = c => [new T.Color(c[0]), new T.Color(c[1]), new T.Color(c[0]).multiplyScalar(0.78), new T.Color(c[0])];
    const places = fill(),
      all = places.flat(),
      dye = [...wear(home), ...wear(away), ...neutral.map(c => new T.Color(c)), pale(home[1]), pale(away[1])];
    cloths(
      S,
      [0, 1, 2, 6, 7].flatMap(k => {
        const rows = places[k].filter(p => p[1] > 3 && p[1] < 24),
          mine = rows.filter(p => p[7] == 0),
          theirs = rows.filter(p => p[7] == 1),
          some = (list, n) => Array.from({length: list.length ? n : 0}, () => list[Math.floor(dice() * list.length)]);
        return [...some(mine, k == 6 || k == 7 ? 7 : k ? 0 : 5), ...some(theirs, k == 1 ? 7 : 2)].map(p => [p[0], p[1], p[2], p[3] * 0.9, p[7]]);
      }),
      dye,
      fog
    );
    const men = people(S, places, keep(skin(PIC.crowd, {once: true, sharp: 1})), dye, fog);

    // --- lamps along the edge of the roof with the glow around them. The last few glows are camera flashes in the crowd
    const face = keep(
      paint(256, 64, (x, w, h) => {
        x.fillStyle = '#11161a';
        x.fillRect(0, 0, w, h);
        for (let i = 0; i < 16; i++) {
          const a = (i % 8) * 32 + 16,
            b = i < 8 ? 16 : 48,
            f = x.createRadialGradient(a, b, 2, a, b, 15);
          f.addColorStop(0, '#ffffff');
          f.addColorStop(0.75, '#ffffff');
          f.addColorStop(1, '#5d6b78');
          x.fillStyle = f;
          x.beginPath();
          x.arc(a, b, 14.5, 0, 7);
          x.fill();
        }
      })
    );
    const lamps = pieces(),
      glow = [],
      FLASH = 14;
    PART.forEach((p, k) => {
      const n = p.round ? 1 : k % 4 ? 4 : 6;
      for (let i = 0; i < n; i++) {
        const [cx, cz, ox, oz] = p.at((i + 0.5) / n, 5.7),
          at = (s, y) => [cx - oz * s, y, cz + ox * s];
        lamps.add(at(-3.4, 30.2), at(3.4, 30.2), at(3.4, 31.9), at(-3.4, 31.9), 0, 1, 0, 1, 2.6, 2.6);
        glow.push([cx, 31.05, cz, 17]);
      }
    });
    lamps.mesh(S, {map: face, fog: false});
    const halo = new T.InstancedBufferGeometry(),
      spot = new T.InstancedBufferAttribute(new Float32Array((glow.length + FLASH) * 4), 4);
    glow.forEach((p, i) => spot.array.set(p, i * 4));
    halo.setAttribute('position', new T.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3));
    halo.setIndex([0, 1, 2, 0, 2, 3]);
    halo.setAttribute('spot', spot);
    halo.instanceCount = glow.length + FLASH;
    const shine = new T.Mesh(
      halo,
      new T.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: T.AdditiveBlending,
        vertexShader:
          'attribute vec4 spot; varying vec2 v; void main() { v = position.xy; vec4 m = viewMatrix * vec4(spot.xyz, 1.); m.xyz -= normalize(m.xyz) * 1.6; m.xy += position.xy * spot.w; gl_Position = projectionMatrix * m; }',
        fragmentShader: `varying vec2 v;
void main() {
  float r = length(v), a = max(0., 1. - r), s = a * a * a * .55 + pow(max(0., 1. - r * 3.2), 2.) * .8 + pow(max(0., 1. - abs(v.y) * 26.), 2.) * a * a * .35;
  gl_FragColor = vec4(vec3(.80, .90, 1.) * s, 1.);
}`
      })
    );
    shine.frustumCulled = false;
    S.add(shine);

    let last = '',
      tick = 0,
      party = 0,
      scored = 0;
    return {
      // v = how glad (1 = a goal), side = whose supporters. No side = both
      cheer(v, side) {
        const j = U.joy.value;
        if (side !== 1) j.x = Math.max(j.x, v);
        if (side !== 0) j.y = Math.max(j.y, v);
        if (v < 1) return;
        party = 7;
        scored = side || 0;
      },
      // a camera that stands inside a stand would see only the nearest backs: that part is left out. Called for every picture, when the camera is in its place
      from(eye) {
        men.forEach((m, k) => {
          if (k == 8) return (m.visible = eye.y > 6 || (Math.abs(eye.x) < 48 && Math.abs(eye.z) < 37.5)); // the stewards have no legs: never from beside them
          const x = eye.x * (k < 5 ? 1 : -1) - LX,
            z = eye.z * (k == 0 || k == 1 || k == 7 ? -1 : 1) - LZ; // metres behind the front walls
          m.visible = k % 2 ? x < -ROUND || z < -ROUND || H(x + ROUND, z + ROUND) < ROUND - 0.6 : (k % 4 ? x : z) < -0.3;
        });
      },
      // behind a close picture the crowd is out of focus: 0 = sharp
      soft(v) {
        U.soft.value = v;
        U.span.value.set(fog.near, fog.far);
      },
      // what the big screens say
      write(score, clock) {
        if (score + clock == last) return;
        last = score + clock;
        const f = x.createLinearGradient(0, 0, 0, 256);
        f.addColorStop(0, '#0e2a4a');
        f.addColorStop(1, '#0a1526');
        x.fillStyle = f;
        x.fillRect(0, 0, 512, 256);
        x.fillStyle = home[0];
        x.fillRect(0, 0, 14, 256);
        x.fillStyle = away[0];
        x.fillRect(498, 0, 14, 256);
        x.textAlign = 'center';
        x.textBaseline = 'middle';
        x.fillStyle = '#ffffff';
        x.font = '700 92px Arial,sans-serif';
        x.fillText(score, 256, 142, 450);
        x.font = '700 40px Arial,sans-serif';
        x.fillText(names[1].join('   v   '), 256, 48, 450);
        x.fillStyle = '#42f59a';
        x.fillText(clock, 256, 220);
        shown.needsUpdate = true;
      },
      step(dt) {
        const j = U.joy.value;
        U.time.value += dt;
        j.x = Math.max(0, j.x - dt * 0.13);
        j.y = Math.max(0, j.y - dt * 0.13);
        party = Math.max(0, party - dt);
        led.offset.x = (led.offset.x + dt * 0.012) % 1;
        led.offset.y = party % 0.9 > 0.28 ? -0.25 - 0.25 * scored : 0;
        tick += dt;
        if (tick < 0.07) return;
        tick = 0;
        for (let i = 0; i < FLASH; i++) {
          const p = Math.max(j.x, j.y) > 0.15 && dice() < 0.5 && all[Math.floor(dice() * all.length)];
          spot.array.set(p ? [p[0], p[1] + 1.7, p[2], rn(0.7, 1.7)] : [0, -9, 0, 0], (glow.length + i) * 4);
        }
        spot.needsUpdate = true;
      },
      // for a slower phone: every second seat stays empty
      thin() {
        for (const m of men) m.geometry.instanceCount = m.half;
      },
      free() {
        trash.forEach(t => t.dispose());
      }
    };
  }

  // ---- the night above the roof. It is drawn last, where nothing else is
  function sky(S) {
    const o = new T.Mesh(
      new T.SphereGeometry(250, 24, 16),
      new T.ShaderMaterial({
        side: T.BackSide,
        depthWrite: false,
        vertexShader: 'varying float h; void main() { h = position.y / 250.; gl_Position = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.); }',
        fragmentShader: 'varying float h; void main() { gl_FragColor = vec4(mix(vec3(.085, .135, .22), vec3(.012, .020, .045), pow(clamp(h, 0., 1.), .55)), 1.); }'
      })
    );
    o.frustumCulled = false;
    o.renderOrder = 9;
    S.add(o);
  }

  function flags(S) {
    const cloth = new T.MeshLambertMaterial({color: '#f3d13b', side: T.DoubleSide}),
      wood = new T.MeshLambertMaterial({color: '#e9e9e9'}),
      all = [];
    for (const x of [-52.5, 52.5])
      for (const z of [-34, 34]) {
        const o = new T.Mesh(new T.CylinderGeometry(0.022, 0.022, 1.5, 6), wood),
          f = new T.Mesh(new T.PlaneGeometry(0.46, 0.32, 6, 1).translate(0.23, 0, 0), cloth);
        o.position.set(x, 0.75, z);
        o.castShadow = true;
        f.position.set(x, 1.32, z);
        S.add(o, f);
        all.push(f);
      }
    return {
      colour: c => cloth.color.set(c).convertSRGBToLinear(),
      step(t) {
        for (const f of all) {
          const p = f.geometry.attributes.position;
          for (let i = 0; i < p.count; i++) p.setZ(i, Math.sin(p.getX(i) * 11 - t * 7 + f.position.z) * p.getX(i) * 0.22);
          p.needsUpdate = true;
        }
      }
    };
  }

  function ball(S) {
    // twelve dark patches where the corners of a twenty-sided body are, seams half-way between them
    const v = [],
      t = (1 + Math.sqrt(5)) / 2;
    for (const a of [-1, 1]) for (const b of [-t, t]) v.push([0, a, b], [a, b, 0], [b, 0, a]);
    const V = v.map(p => new T.Vector3(...p).normalize());
    const cover = paint(512, 256, x => {
      const d = x.createImageData(512, 256),
        P = new T.Vector3();
      for (let j = 0, o = 0; j < 256; j++)
        for (let i = 0; i < 512; i++, o += 4) {
          const u = (i / 512) * PI * 2,
            w = (j / 256) * PI;
          P.set(-Math.cos(u) * Math.sin(w), Math.cos(w), Math.sin(u) * Math.sin(w));
          let a = -1,
            b = -1;
          for (const q of V) {
            const k = P.dot(q);
            if (k > a) {
              b = a;
              a = k;
            } else if (k > b) b = k;
          }
          const dark = a > 0.927,
            seam = Math.abs(a - b) < 0.018 || Math.abs(a - 0.927) < 0.008,
            c = dark ? 28 : seam ? 168 : 244;
          d.data.set([c, c, dark ? 34 : c, 255], o);
        }
      x.putImageData(d, 0, 0);
    });
    const m = new T.Mesh(new T.SphereGeometry(0.112, 24, 16), new T.MeshPhongMaterial({map: cover, specular: '#333333', shininess: 30})),
      ax = new T.Vector3(),
      q = new T.Quaternion();
    m.castShadow = true;
    S.add(m);
    return {
      m,
      // it rolls as far as it moves
      to(x, y, z) {
        const dx = x - m.position.x,
          dz = z - m.position.z,
          d = H(dx, dz);
        if (d > 1e-5 && d < 3) {
          ax.set(dz / d, 0, -dx / d);
          q.setFromAxisAngle(ax, Math.min(d / 0.112, 1.2));
          m.quaternion.premultiply(q);
        }
        m.position.set(x, y, z);
      }
    };
  }

  // ---- floodlights from all four corners. The first one throws the real shadow, the shadows of the others are soft patches
  const LAMP = [
    [-20, 26],
    [27, 20],
    [-25, -24],
    [22, -29]
  ];
  function light(S, size) {
    S.add(new T.HemisphereLight('#cfdcf5', '#38543a', 0.5));
    const L = new T.DirectionalLight('#fffaf0', 1.08),
      c = L.shadow.camera;
    L.castShadow = true;
    L.shadow.mapSize.set(size, size);
    L.shadow.bias = -0.0007;
    L.shadow.normalBias = 0.02;
    c.near = 10;
    c.far = 110;
    S.add(L, L.target);
    [
      ['#eef4ff', 0.26],
      ['#d9e6ff', 0.5],
      ['#e2ecff', 0.46]
    ].forEach(([colour, much], i) => {
      const M = new T.DirectionalLight(colour, much);
      M.position.set(LAMP[i + 1][0], 40, LAMP[i + 1][1]);
      S.add(M);
    });
    let last = 0;
    return {
      L,
      // the shadow map covers r metres around this point
      at(x, z, r) {
        const k = (2 * r) / size;
        x = Math.round(x / k) * k;
        z = Math.round(z / k) * k;
        L.target.position.set(x, 0, z);
        L.position.set(x + LAMP[0][0], 46, z + LAMP[0][1]);
        if (Math.abs(r - last) < 0.5) return;
        last = r;
        c.left = c.bottom = -r;
        c.right = c.top = r;
        c.updateProjectionMatrix();
      }
    };
  }

  // soft dark patches on the grass: one under each man and the ball, and a long faint one for each of the other three floodlights
  function shades(S, men) {
    const t = paint(
      64,
      64,
      x => {
        const g = x.createRadialGradient(32, 32, 2, 32, 32, 31);
        g.addColorStop(0, 'rgba(0,0,0,1)');
        g.addColorStop(0.5, 'rgba(0,0,0,.52)');
        g.addColorStop(1, 'rgba(0,0,0,0)');
        x.fillStyle = g;
        x.fillRect(0, 0, 64, 64);
      },
      {once: true}
    );
    const many = (n, dark) => {
      const m = new T.InstancedMesh(
        new T.PlaneGeometry(1, 1).rotateX(-PI / 2),
        new T.MeshBasicMaterial({map: t, transparent: true, depthWrite: false, opacity: dark}),
        n
      );
      m.frustumCulled = false;
      m.renderOrder = 1;
      S.add(m);
      return m;
    };
    const foot = many(men + 1, 0.42),
      long = many(men * 3, 0.17),
      q = new T.Matrix4(),
      s = new T.Matrix4();
    const way = LAMP.slice(1).map(([x, z]) => [-x / H(x, z), -z / H(x, z), (1.75 * H(x, z)) / 40]);
    return {
      foot,
      long,
      man(i, x, z, on) {
        foot.setMatrixAt(i, q.makeScale(on ? 0.95 : 0, 1, on ? 0.95 : 0).setPosition(x, 0.012, z));
        way.forEach(([dx, dz, len], k) => {
          q.makeRotationY(Math.atan2(dx, dz)).multiply(s.makeScale(on ? 0.5 : 0, 1, on ? len * 1.5 : 0));
          long.setMatrixAt(i * 3 + k, q.setPosition(x + dx * len * 0.55, 0.01, z + dz * len * 0.55));
        });
      },
      ball(x, y, z) {
        const e = 0.34 + cl(y, 0, 6) * 0.12;
        foot.setMatrixAt(men, q.makeScale(e, 1, e).setPosition(x, 0.013, z));
      },
      done() {
        foot.instanceMatrix.needsUpdate = long.instanceMatrix.needsUpdate = true;
      }
    };
  }
  return {load, pitch, tufts, goal, stands, sky, flags, ball, light, shades, LX, LZ, ROUND, TIER};
})();
if (typeof module != 'undefined') module.exports = ST;

// The players: one body, twelve faces that can shout, smile, be sad and blink, kits painted here, and the figure that wears them.
var PL = (function () {
  const T = THREE,
    D = {};

  // ---- the file with the figures: a small index in front, then plain number arrays
  function read(buf) {
    const n = new DataView(buf).getUint32(0, true),
      m = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n)));
    D.m = m;
    D.buf = buf;
    D.at = 4 + n;
    return m;
  }
  const arr = (Kind, o, n) => new Kind(D.buf, D.at + o, n);
  const img = u =>
    new Promise((yes, no) => {
      const i = new Image();
      i.onload = () => yes(i);
      i.onerror = no;
      i.src = u;
    });

  // the body and head number h as one shape. part = 0 skin, 1 shirt, 2 sleeves, 3 shorts, 4 socks, 5 boots, 6 face, 7 loose hair, 8 inside of the mouth.
  // m0, m1, m2 = how far each point moves for a shout, a smile, a sad face and shut eyes (three numbers each)
  function shape(h) {
    const both = [D.m.mesh.body, D.m.mesh['head' + h]],
      nv = both[0].nv + both[1].nv,
      g = new T.BufferGeometry();
    const P = new Float32Array(nv * 3),
      N = new Int8Array(nv * 4),
      U = new Uint16Array(nv * 2),
      B = new Uint8Array(nv * 4),
      W = new Uint8Array(nv * 4),
      K = new Float32Array(nv),
      M = [0, 1, 2].map(() => new Int8Array(nv * 4)),
      I = new Uint16Array(both[0].ni + both[1].ni);
    let v = 0,
      q = 0;
    for (const m of both) {
      const p = arr(Int16Array, m.p, m.nv * 4),
        x = arr(Uint16Array, m.i, m.ni);
      for (let i = 0; i < m.nv; i++) {
        for (let k = 0; k < 3; k++) P[(v + i) * 3 + k] = (p[i * 4 + k] * 2) / 32767;
        K[v + i] = p[i * 4 + 3];
      }
      N.set(arr(Int8Array, m.n, m.nv * 4), v * 4);
      U.set(arr(Uint16Array, m.u, m.nv * 2), v * 2);
      B.set(arr(Uint8Array, m.b, m.nv * 4), v * 4);
      W.set(arr(Uint8Array, m.w, m.nv * 4), v * 4);
      if (m.d != null) {
        const d = arr(Int8Array, m.d, m.nv * 12);
        for (let i = 0; i < m.nv; i++) for (let k = 0; k < 12; k++) M[k >> 2][(v + i) * 4 + (k & 3)] = d[i * 12 + k];
      }
      for (let i = 0; i < m.ni; i++) I[q + i] = x[i] + v;
      v += m.nv;
      q += m.ni;
    }
    g.setAttribute('position', new T.BufferAttribute(P, 3));
    g.setAttribute('normal', new T.BufferAttribute(N, 4, true));
    g.setAttribute('uv', new T.BufferAttribute(U, 2, true));
    g.setAttribute('skinIndex', new T.BufferAttribute(B, 4));
    g.setAttribute('skinWeight', new T.BufferAttribute(W, 4, true));
    g.setAttribute('part', new T.BufferAttribute(K, 1));
    M.forEach((m, k) => g.setAttribute('m' + k, new T.BufferAttribute(m, 4, true)));
    g.setIndex(new T.BufferAttribute(I, 1));
    g.boundingSphere = new T.Sphere(new T.Vector3(0, 0.9, 0), 4);
    return g;
  }

  // ---- a kit. The shirt lies on the picture like a poncho: the neck in the middle (320, 303), the front below it, the back above it, 640 units wide in all.
  // k = {shirt, sleeve, trim, shorts, socks, boots, ink, look, second, weave}. look = plain, stripes, rings, halves, sash, band, column, checks, slant
  const hex = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
  const L = 213,
    R = 427,
    NECK = 303,
    HEM = 518,
    TAIL = 71; // the shirt: left and right edge, neck, lower edge in front and behind
  const LOOK = {
    stripes(x, c) {
      const n = 9,
        w = (R - L) / n;
      x.fillStyle = c;
      for (let i = 1; i < n; i += 2) x.fillRect(L + i * w, TAIL - 12, w, HEM - TAIL + 24);
    },
    rings(x, c) {
      x.fillStyle = c;
      for (let y = 26; y < 240; y += 64) for (const s of [NECK + 20 + y, NECK - 20 - y - 32]) x.fillRect(0, s, 640, 32);
    },
    halves(x, c) {
      x.fillStyle = c;
      x.fillRect(320, 0, 320, 640);
    },
    band(x, c) {
      x.fillStyle = c;
      x.fillRect(L, 376, R - L, 52);
      x.fillRect(L, 176, R - L, 52);
    },
    column(x, c) {
      x.fillStyle = c;
      x.fillRect(278, TAIL - 12, 84, HEM - TAIL + 24);
    },
    sash(x, c) {
      x.strokeStyle = c;
      x.lineWidth = 40;
      x.beginPath();
      x.moveTo(222, NECK + 2);
      x.lineTo(430, HEM);
      x.moveTo(222, NECK - 2);
      x.lineTo(430, TAIL);
      x.stroke();
    },
    slant(x, c) {
      x.fillStyle = c;
      x.beginPath();
      x.moveTo(L, NECK);
      x.lineTo(R + 10, HEM);
      x.lineTo(L, HEM + 10);
      x.moveTo(L, NECK);
      x.lineTo(R + 10, TAIL);
      x.lineTo(L, TAIL - 10);
      x.fill();
    },
    checks(x, c) {
      const w = (R - L) / 7;
      x.fillStyle = c;
      for (let i = 0; i < 7; i++) for (let j = -8; j < 9; j++) if ((i + j) & 1) x.fillRect(L + i * w, NECK + j * w, w, w);
    }
  };
  // patterns woven into the cloth, a little lighter and darker than its colour
  const WEAVE = [
    x => {
      for (let i = L; i < R; i += 7) x.fillRect(i, 0, 1.6, 640);
    },
    x => {
      for (let i = L; i < R; i += 24) x.fillRect(i, 0, 12, 640);
    },
    x => {
      for (let y = 40; y < 560; y += 13) x.fillRect(L, y, R - L, 5);
    },
    x => {
      x.lineWidth = 5;
      for (let i = -300; i < 500; i += 19) {
        x.beginPath();
        x.moveTo(L + i, 0);
        x.lineTo(L + i + 320, 303);
        x.lineTo(L + i, 606);
        x.stroke();
      }
    },
    x => {
      x.lineWidth = 6;
      for (let y = 60; y < 600; y += 26) {
        x.beginPath();
        for (let i = 0; i <= 8; i++) x.lineTo(L + (i * (R - L)) / 8, y + (i % 2) * 13);
        x.stroke();
      }
    },
    x => {
      const f = x.createLinearGradient(0, NECK, 0, HEM),
        b = x.createLinearGradient(0, NECK, 0, TAIL);
      for (const g of [f, b]) {
        g.addColorStop(0.35, 'rgba(0,0,0,0)');
        g.addColorStop(1, 'rgba(0,0,0,.9)');
      }
      x.fillStyle = f;
      x.fillRect(L, NECK, R - L, HEM - NECK);
      x.fillStyle = b;
      x.fillRect(L, TAIL, R - L, NECK - TAIL);
    }
  ];
  function kit(k, S) {
    S = S || 1024;
    const c = document.createElement('canvas');
    c.width = c.height = S;
    const x = c.getContext('2d', {willReadFrequently: true}),
      f = S / 640;
    const box = (a, b, w, h, colour) => {
      x.fillStyle = colour;
      x.fillRect(a, b, w, h);
    };
    x.scale(f, f);
    x.save();
    x.beginPath();
    x.rect(k.look == 'rings' ? 160 : L - 4, 40, k.look == 'rings' ? 320 : R - L + 8, 520);
    x.clip();
    if (LOOK[k.look]) LOOK[k.look](x, k.second);
    if (['stripes', 'rings', 'checks'].includes(k.look)) box(266, 112, 108, 132, k.shirt); // a plain field for the number on the back
    if (k.weave != null) {
      const lum = hex(k.shirt).reduce((a, b) => a + b, 0) / 3;
      x.globalAlpha = lum < 70 ? 0.11 : 0.085;
      x.fillStyle = x.strokeStyle = lum < 70 ? '#ffffff' : '#000000';
      WEAVE[k.weave % WEAVE.length](x);
      x.globalAlpha = 1;
    }
    x.restore();
    // collar, cuffs, side seams, lower edges, shorts, socks
    x.strokeStyle = k.trim;
    x.lineWidth = 9;
    x.beginPath();
    x.ellipse(320, NECK, 27, 23, 0, 0, 7);
    x.stroke();
    for (const a of [166, 462]) box(a, 190, 13, 204, k.trim);
    if (k.sides) for (const a of [L - 6, R - 4]) box(a, TAIL - 12, 10, HEM - TAIL + 24, k.sides);
    for (const a of [0, 457]) box(a, 120, 184, 7, k.trim);
    for (const a of [0, 84, 548, 631]) box(a, 0, 9, 122, k.trim);
    for (const a of [0, 475]) box(a, 200, 165, 17, k.trim);
    if (k.hoop) for (const y of [236, 262]) for (const a of [0, 475]) box(a, y, 165, 10, k.hoop);
    // the name on the chest
    x.font = '700 23px Arial,sans-serif';
    x.textAlign = 'center';
    if (k.edge) {
      x.strokeStyle = k.edge;
      x.lineWidth = 7;
      x.lineJoin = 'round';
      x.strokeText('ProofPick', 320, 410);
    }
    x.fillStyle = k.ink;
    x.fillText('ProofPick', 320, 410);
    const over = x.getImageData(0, 0, S, S).data;
    x.setTransform(1, 0, 0, 1, 0, 0);
    x.drawImage(D.base, 0, 0, S, S);
    const im = x.getImageData(0, 0, S, S),
      o = im.data,
      colour = [null, k.shirt, k.sleeve || k.shirt, k.shorts, k.socks, k.boots || '#f2f2f2'].map(v => v && hex(v)),
      where = parts(S);
    for (let i = 0, j = 0; i < S * S; i++, j += 4) {
      const p = where[i];
      if (!p) continue;
      const a = p < 5 ? over[j + 3] / 255 : 0,
        q = colour[p],
        light = o[j] / (p < 5 ? 232 : 215);
      for (let n = 0; n < 3; n++) o[j + n] = (q[n] * (1 - a) + over[j + n] * a) * light;
    }
    x.putImageData(im, 0, 0);
    const t = new T.CanvasTexture(c);
    t.anisotropy = 4;
    t.encoding = T.sRGBEncoding;
    return t;
  }
  // which part of the body every dot of the picture belongs to
  function parts(S) {
    if (D.partSize === S) return D.parts;
    const c = document.createElement('canvas');
    c.width = c.height = S;
    const x = c.getContext('2d');
    x.imageSmoothingEnabled = false;
    x.drawImage(D.part, 0, 0, S, S);
    const z = x.getImageData(0, 0, S, S).data,
      key = {'200,150,120': 0, '200,40,40': 1, '240,120,40': 2, '40,80,200': 3, '60,180,90': 4, '30,30,30': 5};
    D.parts = new Uint8Array(S * S);
    D.partSize = S;
    for (let i = 0; i < S * S; i++) D.parts[i] = key[z[i * 4] + ',' + z[i * 4 + 1] + ',' + z[i * 4 + 2]] || 0;
    return D.parts;
  }
  // the ten figures side by side: red = the figure, green = the figure with an edge around it
  function digits() {
    const c = document.createElement('canvas');
    c.width = 1024;
    c.height = 128;
    const x = c.getContext('2d');
    x.fillStyle = '#000000';
    x.fillRect(0, 0, 1024, 128);
    x.globalCompositeOperation = 'lighter';
    x.font = '700 112px "Arial Narrow",Arial,sans-serif';
    x.textAlign = 'center';
    x.lineWidth = 15;
    x.lineJoin = 'round';
    x.strokeStyle = '#00ff00';
    x.fillStyle = '#ff0000';
    for (let i = 0; i < 10; i++) {
      x.save();
      x.translate(i * 102.4 + 51.2, 104);
      x.scale(1.08, 1);
      x.strokeText(i, 0, 0);
      x.fillText(i, 0, 0);
      x.restore();
    }
    const t = new T.CanvasTexture(c);
    t.anisotropy = 4;
    return t;
  }

  // ---- how a man is drawn
  const VERTEX = s =>
    s
      .replace('#include <common>', '#include <common>\nattribute float part; attribute vec4 m0, m1, m2; uniform vec4 mood; varying float vPart; varying vec2 vRest;')
      .replace('#include <uv_vertex>', '#include <uv_vertex>\nvPart = part; vRest = position.xy;')
      .replace(
        '#include <begin_vertex>',
        'vec3 transformed = position + (m0.xyz * mood.x + vec3(m0.w, m1.xy) * mood.y + vec3(m1.zw, m2.x) * mood.z + m2.yzw * mood.w) * .04;'
      );
  const FRAGMENT = s =>
    s
      .replace(
        '#include <common>',
        `#include <common>
varying float vPart; varying vec2 vRest; uniform sampler2D heads, digits; uniform vec3 skin, face, ink, low, edge, boot, layer, glove; uniform vec4 num, wears; uniform vec2 cell;
float gloss = .45;
vec2 digit(float n, float x, float y) { return texture2D(digits, vec2((n + clamp(x, .03, .97)) * .1, y)).rg; }
// the number of the man in a box from 0 to 1
vec2 number(vec2 b) {
  float y = clamp(b.y, .02, .98);
  if (min(b.x, b.y) < -.05 || max(b.x, b.y) > 1.05) return vec2(0.);
  return num.x < 0. ? digit(num.y, b.x * 2. - .5, y) : max(digit(num.x, b.x * 2. - .14, y) * step(b.x, .5), digit(num.y, b.x * 2. - .86, y) * step(.5, b.x));
}`
      )
      .replace(
        '#include <map_fragment>',
        `
vec3 c;
if (vPart < 5.5) {
  c = mapTexelToLinear(texture2D(map, vUv)).rgb;
  float light = dot(c, vec3(.333)), arm = (abs(vRest.x) - .21 + 1.428 - vRest.y) * .7071; // metres from the shoulder along the arm
  vec2 d = vec2(0.);
  if (vPart < .5) {
    c *= skin; gloss = 1.7;
    if (vRest.y > .85 && abs(vRest.x) > .2) {
      float shade = clamp(light * 3.6, .45, 1.15);
      if (wears.x > .5 && arm < .535) { c = layer * shade; gloss = .5; }        // a tight winter shirt under the short one
      if (wears.y > .5 && arm > .505) { c = glove * shade; gloss = .8; }        // gloves
    }
  } else if (vPart < 1.5) d = number(vec2((.572 - vUv.x) / .144, (.812 - vUv.y) / .185));
  else if (vPart < 2.5) { if (wears.z > .5 && vRest.x > 0. && arm > .10 && arm < .165) c = vec3(.90, .80, .10) * clamp(light * 4., .55, 1.); } // the captain's band
  else if (vPart > 2.5 && vPart < 3.5) d = number(vec2((vUv.x - .150) / .062, (vUv.y - .806) / .064));
  else if (vPart > 4.5) { c *= boot; gloss = 4.; }
  c = vPart < 2.5 ? mix(mix(c, edge * .8, d.g * wears.w), ink, d.r) : mix(c, low, d.r);
  if (vPart > .5 && vPart < 4.5) c *= .8;
} else {
  vec4 h = texture2D(heads, ((abs(vPart - 7.) < .5 ? vec2(cell.x == 1. ? 0. : 1., 0.) : cell) + vUv) * .25);
  if (abs(vPart - 7.) < .5 && h.a < .35) discard;
  c = sRGBToLinear(vec4(h.rgb, 1.)).rgb * face;
  gloss = 1.5 * smoothstep(.02, .2, c.r);
  if (vPart > 7.5) c *= mix(.26, .72, smoothstep(.34, .5, min(c.g, c.b) / (.02 + c.r) * c.r * 1.6)); // teeth are light, the rest of the mouth is dark
}
diffuseColor.rgb *= c;`
      )
      .replace(
        '#include <normal_fragment_maps>',
        `
vec3 mapN = vPart < 5.5 ? texture2D(normalMap, vUv).xyz * 2. - 1. : vec3(0., 0., 1.);
mapN.xy *= normalScale * (vPart > .5 && vPart < 4.5 ? 1.7 : 1.);
normal = perturbNormal2Arb(-vViewPosition, normal, mapN, faceDirection);`
      )
      .replace('#include <specularmap_fragment>', 'float specularStrength = gloss;')
      // light from the lamps behind him along his outline, most of it from above
      .replace(
        '#include <envmap_fragment>',
        `
float rim = pow(1. - clamp(dot(normal, normalize(vViewPosition)), 0., 1.), 3.) * (.3 + .7 * clamp(dot(normal, vec3(viewMatrix[1])), 0., 1.));
outgoingLight += rim * (diffuseColor.rgb * .9 + .035) * vec3(.80, .90, 1.);`
      );

  // o = {kit, ink, low = number on the shorts, edge, n = number, head = face 0-11, tone = darker skin below 1, boot, layer = winter sleeves, glove, captain}
  function man(o) {
    const lin = c => new T.Color(c || '#ffffff').convertSRGBToLinear(),
      two = o.head == 1 || o.head == 2; // these two have loose hair, seen from both sides
    const u = {
      heads: {value: D.heads},
      digits: {value: D.digits},
      skin: {value: new T.Color()},
      face: {value: new T.Color(1, 1, 1)},
      ink: {value: lin(o.ink)},
      low: {value: lin(o.low || o.ink)},
      edge: {value: lin(o.edge || o.ink)},
      boot: {value: lin(o.boot)},
      layer: {value: lin(o.layer)},
      glove: {value: lin(o.glove)},
      wears: {value: new T.Vector4(o.layer ? 1 : 0, o.glove ? 1 : 0, o.captain ? 1 : 0, o.edge ? 1 : 0)},
      num: {value: new T.Vector4(o.n > 9 ? Math.floor(o.n / 10) : -1, o.n % 10, 0, 0)},
      cell: {value: new T.Vector2(o.head % 4, 3 - Math.floor(o.head / 4))},
      mood: {value: new T.Vector4()}
    };
    // the arms and legs get the skin colour of the neck
    const tone = o.tone || 1,
      neck = D.m.neck[o.head],
      v = i => Math.pow(neck[i] / D.m.arm[i], 2.2);
    u.face.value.setRGB(tone, tone * (tone < 1 ? 0.97 : 1), tone * (tone < 1 ? 0.93 : 1));
    u.skin.value.setRGB(v(0) * u.face.value.r, v(1) * u.face.value.g, v(2) * u.face.value.b);
    const m = new T.MeshPhongMaterial({map: o.kit, normalMap: D.nor, skinning: true, specular: 0x0b0b0b, shininess: 14, side: two ? T.DoubleSide : T.FrontSide});
    m.onBeforeCompile = s => {
      Object.assign(s.uniforms, u);
      s.vertexShader = VERTEX(s.vertexShader);
      s.fragmentShader = FRAGMENT(s.fragmentShader);
    };
    m.customProgramCacheKey = () => 'man' + (two ? 2 : 1);
    const at = D.m.bind,
      bones = D.m.bones.map(n => Object.assign(new T.Bone(), {name: n}));
    D.m.par.forEach((p, i) => {
      if (p < 0) return bones[i].position.fromArray(at[i]);
      bones[p].add(bones[i]);
      bones[i].position.set(at[i][0] - at[p][0], at[i][1] - at[p][1], at[i][2] - at[p][2]);
    });
    const mesh = new T.SkinnedMesh(D.shapes[o.head] || (D.shapes[o.head] = shape(o.head)), m);
    mesh.add(bones[0]);
    mesh.bind(
      new T.Skeleton(
        bones,
        at.map(p => new T.Matrix4().makeTranslation(-p[0], -p[1], -p[2]))
      ),
      new T.Matrix4()
    );
    mesh.frustumCulled = false;
    mesh.castShadow = true;
    mesh.receiveShadow = false;
    return {mesh, bones, u};
  }
  async function load(src) {
    read(await src.bin());
    const [body, nor, heads, part] = await Promise.all([img(src.body), img(src.nor), img(src.heads), img(src.part)]);
    const picture = i => {
      const t = new T.Texture(i);
      t.needsUpdate = true;
      t.anisotropy = 4;
      return t;
    };
    Object.assign(D, {base: body, part, nor: picture(nor), heads: picture(heads), digits: digits(), shapes: {}});
    return D;
  }
  return {load, kit, man, D, LOOKS: Object.keys(LOOK), WEAVES: WEAVE.length};
})();

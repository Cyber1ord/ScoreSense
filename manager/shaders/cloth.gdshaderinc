// The whole kit in one: colours and patterns are worked out here, so every club needs only a few numbers and no picture. Six suits: home, away, the two keepers, the referee and one spare.
// The shirt lies on the picture like a poncho: neck at (320, 303), the front below it, the back above it, 640 wide in all.
uniform sampler2D digits : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D sponsor : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shirt[6];
uniform vec3 sleeve[6];
uniform vec3 shorts[6];
uniform vec3 socks[6];
uniform vec3 trim[6];
uniform vec3 second[6];
uniform vec3 ink[6];
uniform vec3 low[6];
uniform vec3 edge[6];
uniform int edged[6];
uniform int look[6]; // 0 plain, 1 stripes, 2 rings, 3 halves, 4 sash, 5 band, 6 column, 7 checks, 8 slant
uniform int weave[6];
varying float part;
varying flat int suit;
varying flat int number; // below zero: a shirt with nothing on it

// where the shirt goes on under the sleeve: there it lies a little deeper, or it would show through at the shoulder
float tucked(vec2 uv) {
	vec2 q = uv * 640.0;
	float k = (q.y - 286.0) / 70.0;
	return abs(k) < 1.1 ? smoothstep(1.0, 13.0, 253.0 - 30.0 * k * k - min(q.x, 640.0 - q.x)) : 0.0;
}
float inside(float x, float a, float b, float w) { return clamp((x - a) / w + 0.5, 0.0, 1.0) * clamp((b - x) / w + 0.5, 0.0, 1.0); }
float box(vec2 q, vec4 b, vec2 w) { return inside(q.x, b.x, b.x + b.z, w.x) * inside(q.y, b.y, b.y + b.w, w.y); }
float stroke(vec2 p, vec2 a, vec2 b, float r, float w) { vec2 d = b - a; float t = clamp(dot(p - a, d) / dot(d, d), 0.0, 1.0); return clamp((r - length(p - a - d * t)) / w + 0.5, 0.0, 1.0); }
vec2 digit(int n, float x, float y) { return texture(digits, vec2((float(n) + clamp(x, 0.03, 0.97)) * 0.1, 1.0 - clamp(y, 0.01, 0.99))).rg; }
vec2 figure(vec2 b) {
	if (number < 0 || min(b.x, b.y) < -0.02 || max(b.x, b.y) > 1.02) { return vec2(0.0); }
	if (number < 10) { return digit(number, b.x * 2.0 - 0.5, b.y); }
	return max(digit(number / 10, b.x * 2.0 - 0.12, b.y) * step(b.x, 0.5), digit(number % 10, b.x * 2.0 - 0.88, b.y) * step(0.5, b.x));
}

float pattern(vec2 q, vec2 w) {
	int kind = look[suit];
	float down = abs(q.y - 303.0), front = step(303.0, q.y);
	if (kind == 1) { float x = (q.x - 213.0) / 23.778; return inside(abs(mod(x, 2.0) - 1.5), -1.0, 0.5, w.x / 23.778); }
	if (kind == 2) { float y = mod(down - 46.0, 64.0); return inside(y, 0.0, 32.0, w.y) * step(46.0, down); }
	if (kind == 3) { return clamp((q.x - 320.0) / w.x + 0.5, 0.0, 1.0); }
	if (kind == 4) { return max(stroke(q, vec2(222.0, 305.0), vec2(430.0, 518.0), 20.0, w.x) * front, stroke(q, vec2(222.0, 301.0), vec2(430.0, 71.0), 20.0, w.x) * (1.0 - front)); }
	if (kind == 5) { return max(inside(q.y, 376.0, 428.0, w.y), inside(q.y, 176.0, 228.0, w.y)); }
	if (kind == 6) { return inside(q.x, 278.0, 362.0, w.x); }
	if (kind == 7) { vec2 k = floor(vec2(q.x - 213.0, q.y - 303.0) / 30.57); return mod(k.x + k.y, 2.0); }
	if (kind == 8) { return clamp((down - (q.x - 213.0) * 0.96) / w.y + 0.5, 0.0, 1.0); }
	return 0.0;
}

// woven into the cloth: a little lighter and darker than its colour
float woven(vec2 q) {
	int kind = weave[suit];
	if (kind == 0) { return step(0.78, fract(q.x / 7.0)); }
	if (kind == 1) { return step(0.5, fract(q.x / 24.0)); }
	if (kind == 2) { return step(0.62, fract(q.y / 13.0)); }
	if (kind == 3) { return step(0.74, fract((q.x - abs(q.y - 303.0)) / 19.0)); }
	if (kind == 4) { return step(0.77, fract((q.y + abs(mod(q.x, 48.0) - 24.0) * 0.55) / 26.0)); }
	if (kind == 5) { return smoothstep(70.0, 230.0, abs(q.y - 303.0)); }
	return 0.0;
}

vec3 cloth_colour(vec2 uv, out float mark) {
	vec2 q = uv * 640.0, w = max(fwidth(q), vec2(0.02));
	int kind = look[suit];
	vec3 c = shirt[suit], own = trim[suit];
	mark = 0.0;
	if (part < 1.5) {
		float s = pattern(q, w);
		if (kind == 1 || kind == 2 || kind == 7) { s *= 1.0 - box(q, vec4(262.0, 100.0, 116.0, 150.0), w); }
		c = mix(shirt[suit], second[suit], s);
		vec2 n = figure(vec2((0.572 - uv.x) / 0.144, (uv.y - 0.188) / 0.185));
		vec2 f = vec2((uv.x - 0.405) / 0.19, (uv.y - 0.602) / 0.0475);
		if (number >= 0 && f.x > 0.0 && f.x < 1.0 && f.y > 0.0 && f.y < 1.0) { n = max(n, vec2(texture(sponsor, f).r)); }
		if (edged[suit] > 0) { c = mix(c, edge[suit], n.g); }
		c = mix(c, ink[suit], n.r);
		mark = max(n.r, edged[suit] > 0 ? n.g : 0.0);
		vec2 k = (q - vec2(320.0, 303.0)) / vec2(27.0, 23.0);
		c = mix(c, own, inside(length(k) * 25.0, 18.0, 29.5, max(w.x, w.y)));
	} else if (part < 2.5) {
		c = mix(sleeve[suit], own, max(inside(q.x, 166.0, 179.0, w.x), inside(q.x, 462.0, 475.0, w.x)));
	} else if (part < 3.5) {
		float s = 0.0;
		s = max(s, max(max(box(q, vec4(-2.0, 0.0, 11.0, 122.0), w), box(q, vec4(84.0, 0.0, 9.0, 122.0), w)), max(box(q, vec4(548.0, 0.0, 9.0, 122.0), w), box(q, vec4(631.0, 0.0, 11.0, 122.0), w))));
		s = max(s, inside(q.y, 119.5, 127.0, w.y));
		c = mix(shorts[suit], own, s);
		vec2 n = figure(vec2((uv.x - 0.150) / 0.062, (0.194 - uv.y) / 0.064));
		c = mix(c, low[suit], n.r);
		mark = n.r;
	} else {
		c = mix(socks[suit], own, inside(q.y, 200.0, 217.0, w.y));
	}
	float lum = dot(c, vec3(0.3, 0.59, 0.11)), near = clamp(1.0 - w.x * 3.0, 0.0, 1.0);
	if (part < 1.5 || (part > 2.5 && part < 3.5)) { c *= 1.0 + (lum < 0.08 ? 0.22 : -0.07) * woven(q) * (1.0 - mark) * clamp(1.4 - w.x, 0.0, 1.0); }
	// the knit: tiny holes that show only from very near
	vec2 h = q * 2.1; float knit = (0.5 + 0.5 * sin(h.x * 6.2832)) * (0.5 + 0.5 * sin(h.y * 6.2832 + step(0.5, fract(h.x * 0.5)) * 3.1416));
	c *= 1.0 - 0.20 * knit * near * (1.0 - mark);
	return c;
}


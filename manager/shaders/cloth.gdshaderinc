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

varying vec2 place; // of the shirt: metres to the side of its middle, and how high
varying vec2 rims; // metres to the collar and to the nearest hem
varying flat int line_; // his line in the picture with the names
uniform sampler2D names : hint_default_black, filter_linear_mipmap, repeat_disable; // 32 lines

// how far a place lies on the sleeve, seen from the seam at the shoulder (above zero: sleeve)
float beyond_seam(vec2 q) {
	float k = (q.y - 286.0) / 70.0;
	return 253.0 - 30.0 * min(k * k, 2.2) - min(q.x, 640.0 - q.x);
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

// a small shield on the heart: the club's two colours and a rim
vec4 shield(vec2 p, vec2 w) {
	p.x = abs(p.x);
	float d = max(p.x - 0.021, max(p.y - 0.024, -p.y - 0.004)); // the upper part is a box, the lower one runs to a point
	float r = length(vec2(p.x + 0.021, p.y + 0.004)) - 0.042;
	d = p.y > -0.004 ? d : r;
	float a = clamp(0.5 - d / w.y, 0.0, 1.0), rim = clamp(0.5 + (d + 0.0038) / w.y, 0.0, 1.0);
	vec3 line = dot(shirt[suit], vec3(0.3, 0.59, 0.11)) > 0.55 ? ink[suit] * 0.8 : vec3(0.93, 0.91, 0.84);
	return vec4(mix(p.x < 0.0075 || p.y > 0.011 ? second[suit] : ink[suit], line, rim), a);
}

vec3 cloth_colour(vec2 uv, out float mark) {
	vec2 q = uv * 640.0, w = max(fwidth(q), vec2(0.02));
	int kind = look[suit];
	vec3 c = shirt[suit], own = trim[suit];
	vec2 rim = max(fwidth(rims), vec2(0.0002));
	mark = 0.0;
	if (part < 1.5) {
		// the pattern is printed on the flat cloth: 427 dots are one metre
		bool front = q.y > 303.0;
		float down = (1.505 - place.y) * 427.0;
		vec2 p = vec2(320.0 + place.x * 427.0, front ? 303.0 + down : 303.0 - down), m = max(fwidth(place), vec2(0.0002)), wp = m * 427.0;
		float s = pattern(p, wp);
		if (kind == 1 || kind == 2 || kind == 7) { s *= 1.0 - box(p, vec4(258.0, 88.0, 124.0, 186.0), wp); }
		c = mix(shirt[suit], second[suit], s);
		vec2 n = vec2(0.0);
		if (!front) {
			n = figure(vec2((0.112 - place.x) / 0.224, (place.y - 1.100) / 0.250));
			vec2 f = vec2((0.17 - place.x) / 0.34, (1.424 - place.y) / 0.058);
			if (f.x > 0.0 && f.x < 1.0 && f.y > 0.0 && f.y < 1.0) { n = max(n, vec2(texture(names, vec2(f.x, (float(line_) + clamp(f.y, 0.03, 0.97)) / 32.0)).r * smoothstep(0.015, 0.007, m.y))); }
		} else if (number >= 0) {
			vec2 f = vec2((place.x + 0.135) / 0.27, (1.276 - place.y) / 0.0675);
			if (f.x > 0.0 && f.x < 1.0 && f.y > 0.0 && f.y < 1.0) { n = vec2(texture(sponsor, f).r); }
		}
		if (edged[suit] > 0) { c = mix(c, edge[suit], n.g); }
		c = mix(c, ink[suit], n.r);
		mark = max(n.r, edged[suit] > 0 ? n.g : 0.0);
		if (front) {
			vec4 badge = shield(place - vec2(0.082, 1.352), m);
			c = mix(c, badge.rgb, badge.a);
			mark = max(mark, badge.a);
			vec2 l = abs(vec2(place.x + 0.082, place.y - 1.352)); // on the other side a small sign of our own: a six-sided ring
			float six = max(l.x, l.x * 0.5 + l.y * 0.866), sign_ = inside(six, 0.0062, 0.0125, m.y);
			c = mix(c, ink[suit], sign_);
			mark = max(mark, sign_);
		}
		float on = beyond_seam(q);
		c = mix(c, sleeve[suit], clamp(on / w.x + 0.5, 0.0, 1.0));
		c = mix(c, own, max(clamp((0.0165 - rims.x) / rim.x + 0.5, 0.0, 1.0), clamp((0.018 - rims.y) / rim.y + 0.5, 0.0, 1.0) * step(0.0, on)));
	} else if (part < 3.5) {
		float s = 0.0;
		s = max(s, max(max(box(q, vec4(-2.0, 0.0, 11.0, 134.0), w), box(q, vec4(84.0, 0.0, 9.0, 134.0), w)), max(box(q, vec4(548.0, 0.0, 9.0, 134.0), w), box(q, vec4(631.0, 0.0, 11.0, 134.0), w))));
		s = max(s, clamp((0.016 - rims.y) / rim.y + 0.5, 0.0, 1.0));
		c = mix(shorts[suit], own, s);
		vec2 n = figure(vec2((uv.x - 0.150) / 0.062, (0.186 - uv.y) / 0.060));
		c = mix(c, low[suit], n.r);
		mark = n.r;
	} else {
		c = mix(socks[suit], own, inside(q.y, 200.0, 217.0, w.y));
	}
	float lum = dot(c, vec3(0.3, 0.59, 0.11)), near = clamp(1.0 - w.x * 3.0, 0.0, 1.0);
	if (part < 1.5 || (part > 2.5 && part < 3.5)) {
		vec2 z = part < 1.5 ? vec2(320.0 + place.x * 427.0, 303.0 + (1.505 - place.y) * 427.0) : q;
		c *= 1.0 + (lum < 0.08 ? 0.22 : mix(-0.07, -0.03, lum)) * woven(z) * (1.0 - mark) * (part < 1.5 ? step(beyond_seam(q), 0.0) : 1.0) * clamp(1.4 - w.x, 0.0, 1.0);
		c *= 1.0 - 0.16 * box(vec2(rims.y, 0.5), vec4(0.0205, 0.0, 0.0016, 1.0), vec2(rim.y, 1.0)); // the seam of the hem
	}
	// the knit: tiny holes that show only from very near
	vec2 h = q * 2.1; float knit = (0.5 + 0.5 * sin(h.x * 6.2832)) * (0.5 + 0.5 * sin(h.y * 6.2832 + step(0.5, fract(h.x * 0.5)) * 3.1416));
	c *= 1.0 - 0.20 * knit * near * (1.0 - mark);
	return c;
}

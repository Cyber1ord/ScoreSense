// The whole kit in one: colours and patterns are worked out here, so every club needs only a few numbers and no picture.
// The shirt lies on the picture like a poncho: neck at (320, 303), the front below it, the back above it, 640 wide in all.
shader_type spatial;
render_mode unshaded, cull_disabled;
#include "light.gdshaderinc"
uniform sampler2D relief : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D digits : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D sponsor : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D back_name : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shirt : source_color = vec3(0.8, 0.0, 0.0);
uniform vec3 sleeve : source_color = vec3(1.0);
uniform vec3 shorts : source_color = vec3(1.0);
uniform vec3 socks : source_color = vec3(0.8, 0.0, 0.0);
uniform vec3 trim : source_color = vec3(1.0);
uniform vec3 second : source_color = vec3(1.0);
uniform vec3 ink : source_color = vec3(1.0);
uniform vec3 low : source_color = vec3(1.0);
uniform vec3 edge : source_color = vec3(0.0);
uniform bool edged = false;
uniform int look = 0; // 0 plain, 1 stripes, 2 rings, 3 halves, 4 sash, 5 band, 6 column, 7 checks, 8 slant
uniform int weave = 0;
uniform int number = 7;
uniform float shown = 1.0; // 0 = a shirt with nothing on it
varying float part;
varying float open;
varying vec3 at;

float inside(float x, float a, float b, float w) { return clamp((x - a) / w + 0.5, 0.0, 1.0) * clamp((b - x) / w + 0.5, 0.0, 1.0); }
float box(vec2 q, vec4 b, vec2 w) { return inside(q.x, b.x, b.x + b.z, w.x) * inside(q.y, b.y, b.y + b.w, w.y); }
float stroke(vec2 p, vec2 a, vec2 b, float r, float w) { vec2 d = b - a; float t = clamp(dot(p - a, d) / dot(d, d), 0.0, 1.0); return clamp((r - length(p - a - d * t)) / w + 0.5, 0.0, 1.0); }
vec2 digit(int n, float x, float y) { return texture(digits, vec2((float(n) + clamp(x, 0.03, 0.97)) * 0.1, 1.0 - clamp(y, 0.01, 0.99))).rg; }
vec2 figure(vec2 b) {
	if (min(b.x, b.y) < -0.02 || max(b.x, b.y) > 1.02) { return vec2(0.0); }
	if (number < 10) { return digit(number, b.x * 2.0 - 0.5, b.y); }
	return max(digit(number / 10, b.x * 2.0 - 0.12, b.y) * step(b.x, 0.5), digit(number % 10, b.x * 2.0 - 0.88, b.y) * step(0.5, b.x));
}

float pattern(vec2 q, vec2 w) {
	float down = abs(q.y - 303.0), front = step(303.0, q.y);
	if (look == 1) { float x = (q.x - 213.0) / 23.778; return inside(abs(mod(x, 2.0) - 1.5), -1.0, 0.5, w.x / 23.778); }
	if (look == 2) { float y = mod(down - 46.0, 64.0); return inside(y, 0.0, 32.0, w.y) * step(46.0, down); }
	if (look == 3) { return clamp((q.x - 320.0) / w.x + 0.5, 0.0, 1.0); }
	if (look == 4) { return max(stroke(q, vec2(222.0, 305.0), vec2(430.0, 518.0), 20.0, w.x) * front, stroke(q, vec2(222.0, 301.0), vec2(430.0, 71.0), 20.0, w.x) * (1.0 - front)); }
	if (look == 5) { return max(inside(q.y, 376.0, 428.0, w.y), inside(q.y, 176.0, 228.0, w.y)); }
	if (look == 6) { return inside(q.x, 278.0, 362.0, w.x); }
	if (look == 7) { vec2 k = floor(vec2(q.x - 213.0, q.y - 303.0) / 30.57); return mod(k.x + k.y, 2.0); }
	if (look == 8) { return clamp((down - (q.x - 213.0) * 0.96) / w.y + 0.5, 0.0, 1.0); }
	return 0.0;
}

// woven into the cloth: a little lighter and darker than its colour
float woven(vec2 q) {
	if (weave == 0) { return step(0.78, fract(q.x / 7.0)); }
	if (weave == 1) { return step(0.5, fract(q.x / 24.0)); }
	if (weave == 2) { return step(0.62, fract(q.y / 13.0)); }
	if (weave == 3) { return step(0.74, fract((q.x - abs(q.y - 303.0)) / 19.0)); }
	if (weave == 4) { return step(0.77, fract((q.y + abs(mod(q.x, 48.0) - 24.0) * 0.55) / 26.0)); }
	if (weave == 5) { return smoothstep(70.0, 230.0, abs(q.y - 303.0)); }
	return 0.0;
}

void vertex() {
	part = floor(COLOR.g * 10.0 + 0.5);
	open = 0.36 + 0.64 * COLOR.r; // white cloth is never black, however deep the fold: light goes through and around it
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec3 cloth_colour(vec2 uv, out float mark) {
	vec2 q = uv * 640.0, w = max(fwidth(q), vec2(0.02));
	vec3 c = shirt;
	mark = 0.0;
	if (part < 1.5) {
		float s = pattern(q, w);
		if (look == 1 || look == 2 || look == 7) { s *= 1.0 - box(q, vec4(262.0, 100.0, 116.0, 150.0), w); }
		c = mix(shirt, second, s);
		vec2 n = figure(vec2((0.572 - uv.x) / 0.144, (uv.y - 0.188) / 0.185));
		vec2 t = vec2((0.612 - uv.x) / 0.224, (uv.y - 0.392) / 0.052);
		if (t.x > 0.0 && t.x < 1.0 && t.y > 0.0 && t.y < 1.0) { n = max(n, texture(back_name, vec2(t.x, 1.0 - t.y)).rg); }
		vec2 f = vec2((uv.x - 0.405) / 0.19, (uv.y - 0.602) / 0.0475);
		if (f.x > 0.0 && f.x < 1.0 && f.y > 0.0 && f.y < 1.0) { n = max(n, vec2(texture(sponsor, f).r)); }
		n *= shown;
		if (edged) { c = mix(c, edge, n.g); }
		c = mix(c, ink, n.r);
		mark = max(n.r, edged ? n.g : 0.0);
		vec2 k = (q - vec2(320.0, 303.0)) / vec2(27.0, 23.0);
		c = mix(c, trim, inside(length(k) * 25.0, 18.0, 29.5, max(w.x, w.y)));
	} else if (part < 2.5) {
		c = mix(sleeve, trim, max(inside(q.x, 166.0, 179.0, w.x), inside(q.x, 462.0, 475.0, w.x)));
	} else if (part < 3.5) {
		float s = 0.0;
		s = max(s, max(max(box(q, vec4(-2.0, 0.0, 11.0, 122.0), w), box(q, vec4(84.0, 0.0, 9.0, 122.0), w)), max(box(q, vec4(548.0, 0.0, 9.0, 122.0), w), box(q, vec4(631.0, 0.0, 11.0, 122.0), w))));
		s = max(s, inside(q.y, 119.5, 127.0, w.y));
		c = mix(shorts, trim, s);
		vec2 n = figure(vec2((uv.x - 0.150) / 0.062, (0.194 - uv.y) / 0.064));
		c = mix(c, low, n.r * shown);
		mark = n.r * shown;
	} else {
		c = mix(socks, trim, inside(q.y, 200.0, 217.0, w.y));
	}
	float lum = dot(c, vec3(0.3, 0.59, 0.11)), near = clamp(1.0 - w.x * 3.0, 0.0, 1.0);
	if (part < 1.5 || (part > 2.5 && part < 3.5)) { c *= 1.0 + (lum < 0.08 ? 0.22 : -0.07) * woven(q) * (1.0 - mark) * clamp(1.4 - w.x, 0.0, 1.0); }
	// the knit: tiny holes that show only from very near
	vec2 h = q * 2.1; float knit = (0.5 + 0.5 * sin(h.x * 6.2832)) * (0.5 + 0.5 * sin(h.y * 6.2832 + step(0.5, fract(h.x * 0.5)) * 3.1416));
	c *= 1.0 - 0.20 * knit * near * (1.0 - mark);
	return c;
}

void fragment() {
	if (FOR_SHADOW) {
		ALBEDO = NEARNESS(at);
	} else {
		float print;
		vec3 a = cloth_colour(UV, print) * 0.88;
		vec3 r = texture(relief, UV).rgb;
		vec2 s = (r.xy * 2.0 - 1.0) * 1.35;
		float side = FRONT_FACING ? 1.0 : -1.0;
		vec3 n0 = normalize(NORMAL) * side, nv = normalize(n0 + TANGENT * s.x + BINORMAL * s.y);
		mat3 out_of_view = mat3(INV_VIEW_MATRIX);
		vec3 n = out_of_view * nv, v = out_of_view * VIEW;
		float sun = sun_at(at, out_of_view * n0, 0.016, FRAGCOORD.xy), hid = mix(1.0, open, 0.8);
		vec4 nl = clamp((vec4(dot(n, M1), dot(n, M2), dot(n, M3), dot(n, M4)) + 0.10) / 1.21, 0.0, 1.0);
		vec3 light = C1 * nl.x * sun * mix(1.0, open, 0.4) + (C2 * nl.y + C3 * nl.z + C4 * nl.w) * hid + sky_light(n) * open * open;
		float rim = pow(1.0 - max(dot(n, v), 0.0), 3.5);
		vec3 h = normalize(v + M1);
		float gleam = pow(max(dot(n, h), 0.0), mix(9.0, 40.0, print)) * mix(0.035, 0.10, print) * sun;
		vec3 col = a * light + (light * rim * 0.10 + C1 * gleam) * (0.25 + 0.75 * a) * open;
		ALBEDO = film(col * (FRONT_FACING ? 1.0 : 0.25));
	}
}

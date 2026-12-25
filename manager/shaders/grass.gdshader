// The pitch: mown in bands, worn in front of the goals, white lines
shader_type spatial;
render_mode unshaded;
#include "light.gdshaderinc"
uniform sampler2D blades : hint_default_black, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D blots : hint_default_black, filter_linear_mipmap, repeat_enable;
varying vec3 at;

float line(float d, float w) { return clamp((0.062 - abs(d)) / w + 0.5, 0.0, 1.0) * min(1.0, 0.13 / w + 0.22); }
float band(float x) { return clamp((0.25 - abs(fract(x) - 0.5)) * 44.0, -1.0, 1.0); }

float lines(vec2 p, vec2 w) {
	vec2 q = abs(p), m = vec2(q.x - 41.5, q.y), c = q - vec2(52.5, 34.0);
	float inx = step(q.x, 52.56), iny = step(q.y, 34.06), r = length(p) + 1e-3, a = length(m) + 1e-3, k = length(c) + 1e-3, l = 0.0;
	l = max(l, line(q.x - 52.5, w.x) * iny);
	l = max(l, line(q.y - 34.0, w.y) * inx);
	l = max(l, line(p.x, w.x) * iny);
	l = max(l, line(r - 9.15, dot(q, w) / r));
	l = max(l, step(r, 0.16));
	l = max(l, line(q.x - 36.0, w.x) * step(q.y, 20.2));
	l = max(l, line(q.y - 20.15, w.y) * step(36.0, q.x) * inx);
	l = max(l, line(q.x - 47.0, w.x) * step(q.y, 9.2));
	l = max(l, line(q.y - 9.15, w.y) * step(47.0, q.x) * inx);
	l = max(l, line(a - 9.15, dot(abs(m), w) / a) * step(q.x, 36.0));
	l = max(l, step(a, 0.14));
	return max(l, line(k - 1.0, dot(abs(c), w) / k) * inx * iny);
}

void vertex() { at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }

void fragment() {
	vec2 p = at.xz, q = abs(p), s = p * vec2(0.86, 1.12);
	vec4 fine = texture(blots, p * 0.121 + 0.4), wide = texture(blots, p * 0.0173);
	vec3 b = texture(blades, p * 0.93).rgb * 0.62 + texture(blades, vec2(p.y, -p.x) * 0.37 + 0.31).rgb * 0.38;
	vec3 e = normalize(at - CAMERA_POSITION_WORLD);
	float mown = band(p.x / 10.5 + 0.25 + (fine.g - 0.5) * 0.022) * (0.025 - 0.095 * e.z) + band(p.y / 11.33 + 0.75 + (fine.r - 0.5) * 0.022) * (0.016 + 0.08 * e.x);
	vec3 g = mix(vec3(0.031, 0.080, 0.014), vec3(0.052, 0.107, 0.020), clamp(wide.r * 1.5 - 0.25 + (fine.r - 0.5) * 0.7, 0.0, 1.0));
	g *= (1.0 + mown) * (0.86 + 0.28 * wide.g) * (0.90 + 0.20 * fine.b);
	float worn = max(max(1.0 - length((q - vec2(50.2, 0.0)) * vec2(0.26, 0.15)), 0.68 - length(p) * 0.30), 0.42 - abs(q.y - 35.1) * 0.8);
	worn = smoothstep(0.42, 1.05, worn + (fine.g - 0.5) * 0.9 + (fine.b - 0.5) * 0.5) * 0.55;
	g = mix(g, vec3(0.075, 0.070, 0.030), worn) * (0.22 + 1.56 * b);
	g = mix(g, vec3(0.60, 0.64, 0.61) * (0.50 + b.g), lines(p, max(fwidth(p), vec2(1e-4))) * (0.93 - 0.35 * smoothstep(0.55, 0.95, fine.b) - worn * 0.4));
	float low = 1.0 - abs(e.y);
	low *= low;
	g += low * low * vec3(0.012, 0.020, 0.011) * (0.3 + 1.4 * b.g);
	float sun = sun_at(at, vec3(0.0, 1.0, 0.0), 0.022, FRAGCOORD.xy);
	// light from the boards on the grass beside them, and the dark way behind them
	float rim = min(min(38.6 - q.y, 57.2 - q.x), (92.8 - q.x - q.y) * 0.71);
	vec3 c = 1.75 * g * (1.10 - min(dot(s, s) * 0.00008, 0.30)) * (C1 * M1.y * sun + C2 * M2.y + C3 * M3.y + C4 * M4.y + UP) + vec3(0.007, 0.026, 0.014) * exp(-max(rim, 0.0) * 0.85);
	c = mix(c, vec3(0.030, 0.036, 0.044) * (0.88 + 0.24 * fine.b), smoothstep(0.0, -0.12, rim));
	ALBEDO = film(far_away(c, distance(at, CAMERA_POSITION_WORLD)));
}

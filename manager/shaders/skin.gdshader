// Bare skin, eyes and mouth. Light goes on a little under the skin, red light the furthest, so the edge of every shadow is warm.
shader_type spatial;
render_mode unshaded, cull_back;
#include "light.gdshaderinc"
uniform sampler2D colour : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable; // slope in red and green, gloss in blue
uniform vec3 tone = vec3(1.0);
uniform float sweat = 0.35;
uniform float depth = 1.0;
varying float part;
varying float open; // how much sky this point sees
varying vec3 at;

void vertex() {
	part = COLOR.g * 10.0;
	open = part > 7.5 && part < 8.5 ? 0.62 : 0.18 + 0.82 * COLOR.r; // inside the mouth: measured with the mouth shut, so set by hand
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec3 under(vec3 n, vec3 l, vec3 bleed) { return clamp((dot(n, l) + bleed) / ((1.0 + bleed) * (1.0 + bleed)), 0.0, 1.0); }

float shine(vec3 n, vec3 v, vec3 l, float tight) {
	vec3 h = normalize(v + l);
	float nh = max(dot(n, h), 0.0), f = 0.04 + 0.96 * pow(1.0 - max(dot(v, h), 0.0), 5.0);
	return (pow(nh, tight) * (tight + 8.0) * 0.040 * 0.65 + pow(nh, tight * 4.0) * (tight * 4.0 + 8.0) * 0.040 * 0.35) * f * clamp(dot(n, l) * 4.0, 0.0, 1.0);
}

void fragment() {
	if (FOR_SHADOW) {
		ALBEDO = NEARNESS(at);
	} else {
		vec4 c = texture(colour, UV);
		vec3 r = texture(relief, UV).rgb;
		float eye = step(8.5, part), mouth = step(7.5, part) * (1.0 - eye);
		vec2 s = (r.xy * 2.0 - 1.0) * depth * (1.0 - eye);
		// the clear front of the eye stands out further than the ball, so the lamps show above the pupil
		vec2 e = (UV - vec2(0.2633, 0.9323)) / 0.0215;
		s += e * vec2(1.0, 1.0) * 0.36 * eye * (1.0 - smoothstep(0.95, 1.25, length(e)));
		vec3 n0 = normalize(NORMAL), nv = normalize(n0 + TANGENT * s.x + BINORMAL * s.y);
		mat3 out_of_view = mat3(INV_VIEW_MATRIX);
		vec3 n = out_of_view * nv, soft_n = normalize(out_of_view * mix(n0, nv, 0.55)), v = out_of_view * VIEW;
		vec3 a = c.rgb * mix(tone, vec3(1.0), max(eye, mouth));
		a *= mix(1.0, 0.35, mouth * (1.0 - smoothstep(0.25, 0.5, min(c.g, c.b))));
		vec3 bleed = mix(vec3(0.34, 0.12, 0.06), vec3(0.02), max(eye, mouth));
		float sun = sun_at(at, out_of_view * n0, 0.014, FRAGCOORD.xy);
		vec3 lit = pow(vec3(sun), mix(vec3(0.55, 0.9, 1.0), vec3(1.0), max(eye, mouth)));
		float hid = mix(1.0, open, 0.65);
		vec3 light = C1 * lit * vec3(under(soft_n, M1, bleed).r, under(n, M1, bleed).gb) * mix(1.0, open, 0.35);
		light += (C2 * under(n, M2, bleed) + C3 * under(n, M3, bleed) + C4 * under(n, M4, bleed)) * hid;
		vec3 dark = mix(vec3(open * open), vec3(open), vec3(0.90, 0.60, 0.50)); // light that has been from skin to skin is red
		light += sky_light(n) * dark;
		vec3 col = a * light;
		float gloss = mix((0.25 + r.b * 1.1) * (0.55 + sweat), 1.0, eye) * mix(1.0, 0.9, mouth), tight = mix(mix(18.0, 34.0, r.b), 420.0, eye);
		vec3 spark = C1 * sun * shine(n, v, M1, tight) + (C2 * shine(n, v, M2, tight) + C3 * shine(n, v, M3, tight) + C4 * shine(n, v, M4, tight)) * hid;
		float edge = pow(1.0 - max(dot(n, v), 0.0), 4.0);
		vec3 mirror = glint(reflect(-v, n), mix(6.5, 2.0, eye));
		col += spark * gloss + mirror * open * open * mix((0.02 + 0.16 * edge) * gloss, 0.05 + 0.30 * edge, eye);
		ALBEDO = film(col);
	}
}

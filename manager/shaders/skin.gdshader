// Bare skin, eyes and mouth. Light goes on a little under the skin, red light the furthest, so the edge of every shadow is warm.
shader_type spatial;
render_mode unshaded, cull_back;
#include "light.gdshaderinc"
#include "crew.gdshaderinc"
uniform sampler2D colour : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable; // slope in red and green, gloss in blue
global uniform vec4 weather;
uniform float hairy = 0.0; // 1 on a head: there the fourth channel says how much is hair
uniform float sweat = 0.35;
uniform float depth = 1.0;
// Television lights a face from lower than the masts stand, otherwise the eyes lie in dark holes: the same four lamps, 32 degrees high, and a soft light from where the camera is
#define F1 face1
#define F2 face2
#define F3 face3
#define F4 face4
global uniform vec3 face1; // the same lamps, a little lower: under a high light the eyes would be black holes
global uniform vec3 face2;
global uniform vec3 face3;
global uniform vec3 face4;
varying float part;
varying float open; // how much sky this point sees
varying vec3 at;
varying flat vec3 tone; // his skin against the photograph
varying flat vec3 hair; // makes the painted hair lighter or darker

void vertex() {
	part = COLOR.g * 10.0;
	open = part > 7.5 && part < 8.5 ? 0.62 : 0.18 + 0.82 * COLOR.r; // inside the mouth: measured with the mouth shut, so set by hand
	int row = row_of(INSTANCE_CUSTOM.x);
	tone = texelFetch(wear, ivec2(hairy > 0.5 ? 3 : 0, row), 0).rgb;
	hair = texelFetch(wear, ivec2(2, row), 0).rgb;
	express(row, VERTEX_ID, VERTEX, NORMAL);
	VERTEX = lean(row, VERTEX, NORMAL, CAMERA_POSITION_WORLD, 0.006);
	bend(row, CUSTOM0, VERTEX, NORMAL, TANGENT, BINORMAL);
	at = VERTEX;
}

vec3 under(vec3 n, vec3 l, vec3 bleed) { return clamp((dot(n, l) + bleed) / ((1.0 + bleed) * (1.0 + bleed)), 0.0, 1.0); }

float shine(vec3 n, vec3 v, vec3 l, float tight) {
	vec3 h = normalize(v + l);
	float nh = max(dot(n, h), 0.0), f = 0.04 + 0.96 * pow(1.0 - max(dot(v, h), 0.0), 5.0);
	return (pow(nh, tight) * (tight + 8.0) * 0.040 * 0.65 + pow(nh, tight * 4.0) * (tight * 4.0 + 8.0) * 0.040 * 0.35) * f * clamp(dot(n, l) * 4.0, 0.0, 1.0);
}

vec3 n0_out(vec3 n0, mat3 m) { return m * n0; }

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
		vec3 a = c.rgb * mix(mix(tone, hair, hairy * smoothstep(0.25, 0.75, (c.a - 0.251) / 0.749)), vec3(1.0 + 0.06 * eye), max(eye, mouth));
		a = mix(a, a * vec3(1.03, 0.99, 0.96), mouth);
		vec3 bleed = mix(vec3(0.27, 0.13, 0.08), vec3(0.02), max(eye, mouth));
		float sun = sun_at(at, out_of_view * n0, 0.014, FRAGCOORD.xy);
		vec3 lit = pow(vec3(sun), mix(vec3(0.55, 0.9, 1.0), vec3(1.0), max(eye, mouth)));
		float hid = mix(1.0, open, 0.45);
		vec3 light = C1 * 0.86 * lit * vec3(under(soft_n, F1, bleed).r, under(n, F1, bleed).gb) * mix(1.0, open, 0.30);
		light += (C2 * under(n, F2, bleed) + C3 * under(n, F3, bleed) + C4 * under(n, F4, bleed)) * hid * 0.95;
		light += vec3(0.40, 0.385, 0.365) * under(soft_n, normalize(v + vec3(0.0, 0.25, 0.0)), bleed) * mix(1.0, open, 0.55);
		// light from below comes back from shirt and grass: without it the lower side of the upper lip is a black line
		float lips = hairy * (1.0 - smoothstep(0.055, 0.085, abs(UV.x - 0.5))) * (1.0 - smoothstep(0.012, 0.030, abs(UV.y - 0.404)));
		light += vec3(0.46, 0.36, 0.32) * lips * max(0.15 - soft_n.y, 0.0);
		vec3 dark = mix(vec3(mix(open * open, open, 0.5)), vec3(open), vec3(0.95, 0.70, 0.60)); // light that has been from skin to skin is red
		light += sky_light(n) * 0.9 * dark;
		// into the mouth the light falls from the front, through the opening: it reaches the teeth, hardly the tongue, and not the throat
		float upper = abs(length(UV - vec2(0.0097, 0.8130)) - 0.1190), lower = abs(length(UV - vec2(0.1443, 0.8130)) - 0.1290);
		float front = step(0.72, UV.y) * step(UV.y, 0.905) * max(step(0.075, UV.x) * (1.0 - smoothstep(0.012, 0.022, upper)), step(UV.x, 0.062) * (1.0 - smoothstep(0.012, 0.022, lower)));
		light = mix(light, vec3(1.02, 0.98, 0.93) * (0.40 + 0.60 * max(dot(n, v), 0.0)) * mix(0.17, 1.38, front), mouth);
		vec3 col = a * light;
		float gloss = mix((0.25 + r.b * 1.1) * (0.55 + sweat + 0.7 * weather.x), 1.0, eye) * mix(1.0, 0.9, mouth), tight = mix(mix(18.0, 34.0, r.b), 420.0, eye);
		vec3 spark = C1 * sun * shine(n, v, F1, tight) + (C2 * shine(n, v, F2, tight) + C3 * shine(n, v, F3, tight) + C4 * shine(n, v, F4, tight)) * hid;
		// the photographer's lamp beside the camera: a small bright window in the eye, a soft shine on brow, nose and cheekbone
		vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), v)), near_lamp = normalize(v - right * 0.42 + vec3(0.0, 0.40, 0.0));
		vec3 nh = normalize(v + near_lamp);
		spark += vec3(1.0, 0.98, 0.95) * (eye * 0.55 * smoothstep(0.9925, 0.9965, dot(normalize(n0_out(n0, out_of_view)), nh)) + (1.0 - max(eye, mouth)) * 0.030 * (0.4 + 1.2 * r.b) * pow(max(dot(n, nh), 0.0), 22.0));
		float edge = pow(1.0 - max(dot(n, v), 0.0), 4.0);
		vec3 mirror = glint(reflect(-v, n), mix(6.5, 2.0, eye));
		col += spark * gloss + mirror * open * open * mix((0.02 + 0.16 * edge) * gloss, 0.05 + 0.30 * edge, eye);
		ALBEDO = film(col);
	}
}

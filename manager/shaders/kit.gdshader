shader_type spatial;
render_mode unshaded, cull_disabled;
#include "light.gdshaderinc"
#include "crew.gdshaderinc"
#include "cloth.gdshaderinc"
uniform sampler2D relief : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable;
global uniform vec4 weather;
varying float open;
varying vec3 at;

void vertex() {
	int row = row_of(INSTANCE_CUSTOM.x);
	place = UV2;
	rims = COLOR.ba * 0.05;
	line_ = row;
	part = floor(COLOR.g * 10.0 + 0.5);
	open = 0.50 + 0.50 * COLOR.r; // white cloth is never black, however deep the fold: light goes through and around it
	suit = int(texelFetch(wear, ivec2(0, row), 0).w + 0.5);
	number = int(floor(texelFetch(wear, ivec2(1, row), 0).w + 0.5));
	// where it hangs loose the cloth lags behind the runner and flaps
	vec3 q = VERTEX;
	float high = VERTEX.y;
	float loose = part < 1.5 ? max(smoothstep(1.16, 0.92, q.y), smoothstep(0.24, 0.42, abs(q.x))) : part < 3.5 ? smoothstep(0.84, 0.56, q.y) : 0.0;
	vec4 run = texelFetch(crew, ivec2(69, row), 0);
	float v = min(length(run.xz), 9.0), beat = run.w * (7.0 + v * 1.3) + float(row) * 2.4;
	// it only ever swings away from the body, never through it
	q += NORMAL * loose * (1.3 + sin(beat + q.y * 23.0 + q.x * 9.0) + 0.6 * sin(beat * 1.7 - q.x * 21.0 + q.z * 17.0)) * (0.0012 + 0.0009 * v);
	q = lean(row, q, NORMAL, CAMERA_POSITION_WORLD, part < 3.5 ? 0.021 : 0.007);
	bend(row, CUSTOM0, q, NORMAL, TANGENT, BINORMAL);
	q -= vec3(run.x, 0.0, run.z) * loose * 0.0034 * smoothstep(-0.1, 0.7, -dot(NORMAL, vec3(run.x, 0.0, run.z)) / max(v, 1.0));
	// the top of the shorts is drawn a little further away than it is: whatever a thigh does, it stays behind the shirt
	if (part > 2.5 && part < 3.5) { q += normalize(q - CAMERA_POSITION_WORLD) * 0.05 * smoothstep(0.79, 0.86, high); }
	VERTEX = q;
	at = q;
}

void fragment() {
	if (FOR_SHADOW) {
		ALBEDO = NEARNESS(at);
	} else {
		float print;
		vec3 a = cloth_colour(UV, print) * 0.88;
		vec3 r = texture(relief, UV).rgb;
		vec2 s = (r.xy * 2.0 - 1.0) * (1.55 + 0.9 * show);
		float crease = 0.0;
		if (part < 1.5) { // a loose shirt: folds that run from the armpits down to the waist, for every man others
			float own = float(line_) * 1.7, side_ = abs(place.x), down = clamp((1.40 - place.y) / 0.45, 0.0, 1.0);
			float a1 = place.y * 31.0 - side_ * 24.0 + 1.6 * sin(place.x * 17.0 + own), a2 = place.x * 34.0 + 2.1 * sin(place.y * 13.0 + own * 2.0);
			float w1 = smoothstep(0.03, 0.12, side_) * (1.0 - smoothstep(0.15, 0.20, side_)) * (1.0 - 0.5 * down), w2 = down * down;
			vec2 bow = vec2(-24.0 * sign(place.x), 31.0) * 0.0060 * cos(a1) * w1 + vec2(34.0, 9.0) * 0.0055 * cos(a2) * w2;
			bow *= 0.30; // the real folds are in the cloth; these only make sure that no two men have the same ones
			s += vec2(bow.x, -bow.y) * (1.0 + 1.1 * show);
			crease = max(0.0, -sin(a1)) * w1 * 0.10 + max(0.0, -sin(a2)) * w2 * 0.09;
			crease *= 0.30 * (1.0 + 1.3 * show);
		}
		// dyed cloth is never as loud as paint; soaked with rain it is darker
		a = mix(vec3(dot(a, vec3(0.3, 0.59, 0.11))), a, 0.93) * (0.84 - 0.20 * weather.x) * (1.0 - crease);
		float side = FRONT_FACING ? 1.0 : -1.0;
		vec3 n0 = normalize(NORMAL) * side, nv = normalize(n0 + TANGENT * s.x + BINORMAL * s.y);
		mat3 out_of_view = mat3(INV_VIEW_MATRIX);
		vec3 n = out_of_view * nv, v = out_of_view * VIEW;
		// what falls into a fold comes back from the cloth beside it: the brighter the cloth, the less a fold is dark, and it keeps its colour
		float deep = open * mix(0.35, 1.0, r.z), sun = sun_at(at, out_of_view * n0, 0.016, FRAGCOORD.xy);
		vec3 dim = max(vec3(deep), ((deep * (2.0404 * a - 0.3324) + (0.6417 - 4.7951 * a)) * deep + (2.7552 * a + 0.6903)) * deep), hid = mix(vec3(1.0), dim, 0.85);
		vec4 nl = clamp((vec4(dot(n, M1), dot(n, M2), dot(n, M3), dot(n, M4)) + 0.10) / 1.21, 0.0, 1.0);
		vec3 light = C1 * nl.x * sun * mix(vec3(1.0), dim, 0.45) + (C2 * nl.y + C3 * nl.z + C4 * nl.w) * hid + sky_light(n) * dim;
		float rim = pow(1.0 - max(dot(n, v), 0.0), 3.5);
		vec3 h = normalize(v + M1);
		float gleam = pow(max(dot(n, h), 0.0), mix(9.0, 40.0, print)) * (mix(0.035, 0.10, print) + 0.10 * weather.x) * sun;
		vec3 col = a * light + (light * rim * 0.10 + C1 * gleam) * (0.25 + 0.75 * a) * deep + edge_light(n, v) * (0.12 + 0.88 * a) * 0.95 * open;
		ALBEDO = film(col * (FRONT_FACING ? 1.0 : 0.25));
	}
}

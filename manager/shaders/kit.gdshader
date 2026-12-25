shader_type spatial;
render_mode unshaded, cull_disabled;
#include "light.gdshaderinc"
#include "crew.gdshaderinc"
#include "cloth.gdshaderinc"
uniform sampler2D relief : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable;
varying float open;
varying vec3 at;

void vertex() {
	int row = row_of(INSTANCE_CUSTOM.x);
	part = floor(COLOR.g * 10.0 + 0.5);
	open = 0.36 + 0.64 * COLOR.r; // white cloth is never black, however deep the fold: light goes through and around it
	suit = int(texelFetch(wear, ivec2(0, row), 0).w + 0.5);
	number = int(floor(texelFetch(wear, ivec2(1, row), 0).w + 0.5));
	// where it hangs loose the cloth lags behind the runner and flaps
	vec3 q = VERTEX;
	if (part < 1.5) { q -= NORMAL * tucked(UV) * 0.022; }
	float loose = part < 1.5 ? smoothstep(1.16, 0.92, q.y) : part < 2.5 ? smoothstep(0.24, 0.42, abs(q.x)) : part < 3.5 ? smoothstep(0.84, 0.56, q.y) : 0.0;
	vec4 run = texelFetch(crew, ivec2(69, row), 0);
	float v = min(length(run.xz), 9.0), beat = run.w * (7.0 + v * 1.3) + float(row) * 2.4;
	// it only ever swings away from the body, never through it
	q += NORMAL * loose * (1.3 + sin(beat + q.y * 23.0 + q.x * 9.0) + 0.6 * sin(beat * 1.7 - q.x * 21.0 + q.z * 17.0)) * (0.0012 + 0.0009 * v);
	bend(row, CUSTOM0, q, NORMAL, TANGENT, BINORMAL);
	q -= vec3(run.x, 0.0, run.z) * loose * 0.0034 * smoothstep(-0.1, 0.7, -dot(NORMAL, vec3(run.x, 0.0, run.z)) / max(v, 1.0));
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

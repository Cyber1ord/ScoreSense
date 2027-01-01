// Kit, arms, legs and boots of one man in one piece, for men who are small in the picture: then all of them are drawn at once
shader_type spatial;
render_mode unshaded, cull_disabled;
#include "light.gdshaderinc"
#include "crew.gdshaderinc"
#include "cloth.gdshaderinc"
uniform sampler2D relief : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D bare : source_color, filter_linear_mipmap, repeat_disable;
varying float open;
varying vec3 at;
varying flat vec3 tint;
varying flat vec3 boots_;
varying flat int extra;
varying float arm;

void vertex() {
	int row = row_of(INSTANCE_CUSTOM.x);
	place = UV2;
	rims = COLOR.ba * 0.05;
	line_ = row;
	part = floor(COLOR.g * 10.0 + 0.5); // 1 to 4 kit, 5 boots, 6 skin
	open = part < 4.5 ? 0.50 + 0.50 * COLOR.r : part < 5.5 ? 0.62 + 0.38 * COLOR.r : 0.36 + 0.64 * COLOR.r;
	vec4 a = texelFetch(wear, ivec2(0, row), 0), b = texelFetch(wear, ivec2(1, row), 0);
	suit = int(a.w + 0.5);
	number = int(floor(b.w + 0.5));
	tint = part > 5.5 ? a.rgb : b.rgb;
	float high = VERTEX.y;
	boots_ = b.rgb;
	extra = extras(row);
	arm = part > 5.5 ? along_arm(VERTEX) : 0.0;
	VERTEX = lean(row, VERTEX, NORMAL, CAMERA_POSITION_WORLD, part < 3.5 ? 0.021 : part > 5.5 ? 0.006 : 0.007);
	bend(row, CUSTOM0, VERTEX, NORMAL, TANGENT, BINORMAL);
	if (part > 2.5 && part < 3.5) { VERTEX += normalize(VERTEX - CAMERA_POSITION_WORLD) * 0.05 * smoothstep(0.79, 0.86, high); }
	at = VERTEX;
}

void fragment() {
	if (FOR_SHADOW) {
		ALBEDO = NEARNESS(at);
	} else {
		float print;
		vec3 a;
		vec2 s = vec2(0.0);
		if (part < 4.5) {
			a = cloth_colour(UV, print) * 0.88;
			a = mix(vec3(dot(a, vec3(0.3, 0.59, 0.11))), a, 0.88);
			s = (texture(relief, UV).xy * 2.0 - 1.0) * 1.35;
		} else {
			print = 0.0;
			a = part > 5.5 ? texture(bare, UV).rgb * tint : tint * 0.66;
			if (extra != 0 && arm > 0.5) { vec4 on_ = arm_cloth(arm, extra, sleeve[suit], boots_); a = mix(a, on_.rgb * 0.88, on_.a); }
		}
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

shader_type spatial;
render_mode unshaded;
#include "light.gdshaderinc"
#include "crew.gdshaderinc"
uniform sampler2D colour : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable;
varying float open;
varying vec3 at;
varying flat vec3 boot;
void vertex() {
	int row = row_of(INSTANCE_CUSTOM.x);
	open = COLOR.r;
	boot = texelFetch(wear, ivec2(1, row), 0).rgb;
	VERTEX = lean(row, VERTEX, NORMAL, CAMERA_POSITION_WORLD, 0.007);
	bend(row, CUSTOM0, VERTEX, NORMAL, TANGENT, BINORMAL);
	at = VERTEX;
}
void fragment() {
	if (FOR_SHADOW) {
		ALBEDO = NEARNESS(at);
	} else {
		float g = texture(colour, UV).r;
		vec3 r = texture(relief, UV).rgb;
		vec2 s = r.xy * 2.0 - 1.0;
		mat3 out_of_view = mat3(INV_VIEW_MATRIX);
		vec3 n = out_of_view * normalize(NORMAL + TANGENT * s.x + BINORMAL * s.y), v = out_of_view * VIEW, a = boot * g * 1.05;
		float sun = sun_at(at, out_of_view * NORMAL, 0.014, FRAGCOORD.xy);
		vec4 nl = clamp(vec4(dot(n, M1), dot(n, M2), dot(n, M3), dot(n, M4)), 0.0, 1.0);
		vec3 col = a * (C1 * nl.x * sun + (C2 * nl.y + C3 * nl.z + C4 * nl.w) * open + sky_light(n) * open);
		float f = 0.04 + 0.5 * pow(1.0 - max(dot(n, v), 0.0), 5.0);
		vec3 h = normalize(v + M1);
		col += C1 * sun * pow(max(dot(n, h), 0.0), 60.0) * 0.35 * (0.4 + r.b) + glint(reflect(-v, n), 4.0) * f * open + edge_light(n, v) * (0.10 + 0.6 * a);
		ALBEDO = film(col);
	}
}

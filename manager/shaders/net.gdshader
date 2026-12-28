// The goal net: square meshes of 12 centimetres. How far every knot has moved comes from the cloth in core/src/net.h
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
#include "light.gdshaderinc"
uniform sampler2D moved : filter_nearest, repeat_disable;
void vertex() {
	VERTEX += texelFetch(moved, ivec2(VERTEX_ID % 64, VERTEX_ID / 64), 0).xyz;
}
void fragment() {
	vec2 q = vec2(UV.x * 1.75, UV.y); // both now count meshes
	vec2 w = max(fwidth(q), vec2(0.0005));
	vec2 d = abs(fract(q) - 0.5) - 0.5; // 0 on a string
	vec2 on = clamp((d + 0.075) / w + 0.5, 0.0, 1.0) * min(vec2(1.0), 0.24 / w + 0.30);
	ALBEDO = film(vec3(0.74, 0.79, 0.81));
	ALPHA = 0.92 * max(on.x, on.y);
}

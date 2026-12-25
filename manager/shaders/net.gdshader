// The goal net: a honeycomb of 21 by 12 centimetres. The ball leaves a dent that swings out and dies away
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
#include "light.gdshaderinc"
uniform vec4 hit = vec4(0.0); // height, place across, how deep now
varying vec3 at;
void vertex() {
	float e = exp(-(pow(VERTEX.y - hit.x, 2.0) / 0.9 + pow(VERTEX.z - hit.y, 2.0) / 2.2)) * min(1.0, VERTEX.y / 0.5 + 0.35);
	VERTEX.x += hit.z * e * step(0.5, COLOR.r);
}
float line(vec2 p, vec2 a, vec2 b) { vec2 d = b - a; float t = clamp(dot(p - a, d) / dot(d, d), 0.0, 1.0); return length((p - a - d * t) * vec2(1.0, 0.57)); }
void fragment() {
	vec2 p = fract(UV);
	p = abs(p - 0.5); // the piece is the same in all four quarters: a cell in the middle, a quarter of one in every corner
	float d = min(line(p, vec2(0.3333, 0.0), vec2(0.1667, 0.5)), line(p, vec2(0.3333, 0.0), vec2(0.5, 0.0))), w = max(fwidth(UV.x), 0.0005);
	ALBEDO = film(vec3(0.72, 0.78, 0.80));
	ALPHA = 0.80 * clamp((0.020 - d) / w + 0.5, 0.0, 1.0) * min(1.0, 0.05 / w + 0.30);
}

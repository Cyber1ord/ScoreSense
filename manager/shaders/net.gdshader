// The goal net: a honeycomb of 21 by 12 centimetres. The ball leaves a dent that swings out and dies away
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
#include "light.gdshaderinc"
uniform vec3 at_a = vec3(0.0); // where the ball meets it, and how far it is pushed there: one for the back, one for side or roof
uniform vec3 push_a = vec3(0.0);
uniform vec3 at_b = vec3(0.0);
uniform vec3 push_b = vec3(0.0);
uniform float swing = 0.0; // the whole net trembles after it
float dent(vec3 p, vec3 at) { vec3 d = p - at; float q = dot(d, d); return 0.72 * exp(-q / 0.16) + 0.28 * exp(-q / 1.7); }
void vertex() {
	vec3 p = VERTEX;
	float held = smoothstep(0.0, 0.40, p.x) * min(1.0, p.y / 0.35 + 0.15); // tied to the posts, the bar and the frame on the ground
	VERTEX += (push_a * dent(p, at_a) + push_b * dent(p, at_b)) * held;
	VERTEX.x += swing * held * sin(p.y * 3.1 + p.z * 1.7) * step(1.4, p.x);
	VERTEX.z += swing * held * 0.6 * sin(p.y * 2.7 + p.x * 3.0) * step(3.7, abs(p.z));
}
float line(vec2 p, vec2 a, vec2 b) { vec2 d = b - a; float t = clamp(dot(p - a, d) / dot(d, d), 0.0, 1.0); return length((p - a - d * t) * vec2(1.0, 0.57)); }
void fragment() {
	vec2 p = fract(UV);
	p = abs(p - 0.5); // the piece is the same in all four quarters: a cell in the middle, a quarter of one in every corner
	float d = min(line(p, vec2(0.3333, 0.0), vec2(0.1667, 0.5)), line(p, vec2(0.3333, 0.0), vec2(0.5, 0.0))), w = max(fwidth(UV.x), 0.0005);
	ALBEDO = film(vec3(0.72, 0.78, 0.80));
	ALPHA = 0.80 * clamp((0.020 - d) / w + 0.5, 0.0, 1.0) * min(1.0, 0.05 / w + 0.30);
}

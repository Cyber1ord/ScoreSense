// Big flags on poles, swung from side to side, faster when a goal is celebrated
shader_type spatial;
render_mode unshaded, cull_disabled, skip_vertex_transform;
#include "light.gdshaderinc"
uniform vec3 dye[18];
global uniform float now;
global uniform vec2 joy;
varying vec3 one;
varying vec3 two;
varying vec2 where;
varying float light;
void vertex() {
	vec4 own = INSTANCE_CUSTOM;
	vec3 seat = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	float glad = own.y > 0.5 ? joy.y : joy.x, t = now * (1.3 + own.x * 0.6) + own.x * 40.0, swing = sin(t) * (0.40 + 0.25 * glad), x = VERTEX.x, wave = sin(x * 6.5 - now * 5.5 + own.x * 20.0);
	vec2 up = vec2(sin(swing), cos(swing)), away = vec2(up.y, -up.x), p = up * (1.9 + VERTEX.y * 1.15) + away * x * 1.75 + vec2(0.0, wave * 0.13 * x - x * x * 0.22), way = normalize(vec2(VIEW_MATRIX[0][0], VIEW_MATRIX[2][0]));
	int k = own.y > 0.5 ? 4 : 0;
	one = dye[k];
	two = dye[k + 1];
	where = VERTEX.xy;
	light = own.z * (1.05 + 0.30 * cos(x * 6.5 - now * 5.5 + own.x * 20.0) * min(1.0, x * 2.0));
	if (roof.w > 0.5) { light *= mix(1.1, 1.9, roof_at(seat)); }
	VERTEX = (VIEW_MATRIX * vec4(seat.x + way.x * p.x, seat.y + 0.55 + p.y, seat.z + way.y * p.x, 1.0)).xyz;
}
void fragment() {
	vec3 c = where.x < 0.025 ? vec3(0.8) : mix(one, two, step(0.333, where.y) * step(where.y, 0.666));
	ALBEDO = film(far_away(c * light, -VERTEX.z));
}

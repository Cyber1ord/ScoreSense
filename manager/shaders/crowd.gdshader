// The people: one flat picture each, always turned to the camera. Sixteen men in six poses, photographed from our own figures.
// Custom data: face, a number of his own from 0 to 1, colour of the clothes, side (2 = staff) plus light
shader_type spatial;
render_mode unshaded, cull_disabled, skip_vertex_transform;
#include "light.gdshaderinc"
uniform sampler2D pic : source_color, repeat_disable, filter_linear_mipmap;
uniform vec3 dye[18];
global uniform float now;
global uniform vec2 joy; // how glad the supporters of each side are
global uniform float soft; // how far out of focus
varying vec3 wear;
varying vec3 wool;
varying vec2 where;
varying float light;
varying float blur;
void vertex() {
	vec4 own = INSTANCE_CUSTOM;
	vec3 seat = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	float side = floor(own.w + 0.02), c = own.y, glad = side > 1.5 ? 0.0 : side > 0.5 ? joy.y : joy.x, beat = now * (1.5 + c * 0.8) + c * 50.0, up = step(c * 0.86 + 0.03, glad), pose = 0.0;
	if (up > 0.5) { pose = 3.0 + step(0.5, fract(beat * 0.9)); } // both arms in the air
	else if (side < 1.5 && fract(c * 7.31) < 0.13 + glad * 0.6) { pose = 1.0 + step(0.5, fract(beat * 2.1)); } // he claps
	else if (side < 1.5 && fract(c * 13.7) < 0.03) { pose = 5.0; } // he holds up his scarf
	vec2 box = pose > 2.5 ? vec2(1.0) : vec2(0.70, 0.73), way = normalize(vec2(VIEW_MATRIX[0][0], VIEW_MATRIX[2][0]));
	float big = 0.95 + 0.12 * fract(c * 3.3), ax = VERTEX.x * box.x, h = VERTEX.y * box.y;
	seat.xz += way * (ax * 1.12 * big + sin(beat * 0.7) * 0.02);
	seat.y += 0.70 + (side > 1.5 ? 0.55 : 0.0) + h * 1.68 * big + up * abs(sin(beat * 2.9)) * 0.26; // the stewards stand: their vests show above the boards
	where = vec2((own.x + 0.5 + ax) / 16.0, 1.0 - (11.0 - pose + h) / 12.0);
	light = 1.35 * (own.w - side) / 0.9 * (0.74 + 0.28 * fract(c * 5.9)) * (1.0 + up * 0.12);
	if (roof.w > 0.5) { light *= mix(1.1, 1.9, roof_at(seat)); }
	wear = dye[int(own.z + 0.5)] * light;
	wool = dye[side > 0.5 ? 17 : 16] * light;
	VERTEX = (VIEW_MATRIX * vec4(seat, 1.0)).xyz;
	blur = soft * clamp((PROJECTION_MATRIX[1][1] / max(-VERTEX.z, 1.0) - 0.045) / 0.04, 0.0, 1.0); // small people would vanish when they are blurred
}
void fragment() {
	vec4 t = texture(pic, where, blur);
	vec3 m = texture(pic, where + vec2(0.0, 0.5), blur).rgb;
	if (clamp((t.a - 0.45) / max(fwidth(t.a), 1e-3) + 0.5, 0.0, 1.0) < 0.3) { discard; }
	ALBEDO = film(far_away(t.rgb * mix(mix(vec3(light), wear, m.r), wool, m.g), -VERTEX.z) * (1.0 - 0.52 * show));
}

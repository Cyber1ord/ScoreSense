// Rain and snow: a box of drops around the camera that never runs empty
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, skip_vertex_transform;
global uniform float now;
global uniform vec4 weather; // how wet, how much snow lies, 1 = it is snowing (0 rain), how grey the sky is
global uniform vec3 above;
uniform vec3 middle = vec3(0.0);
uniform vec3 span = vec3(26.0, 16.0, 26.0);
varying float pale;
varying vec2 v;
void vertex() {
	vec4 own = INSTANCE_CUSTOM;
	float snow = weather.z, fast = mix(13.0, 1.5, snow) * (0.8 + 0.4 * own.w);
	vec3 way = normalize(mix(vec3(0.16, -1.0, 0.07), vec3(0.35, -1.0, 0.2), snow)), p = own.xyz * span + way * now * fast;
	p.xz += snow * 0.35 * vec2(sin(now * (0.9 + own.w) + own.x * 40.0), cos(now * (0.7 + own.y) + own.z * 40.0));
	p = mod(p - middle, span) + middle - span * 0.5;
	vec3 to = normalize(p - CAMERA_POSITION_WORLD), side = normalize(cross(way, to));
	vec3 up = mix(way, cross(side, to), snow);
	float broad = mix(0.0095, 0.030 + 0.022 * own.w, snow), tall = mix(0.26 + 0.20 * own.w, 0.030 + 0.022 * own.w, snow);
	float away = length(p - CAMERA_POSITION_WORLD);
	broad *= mix(clamp(away / 7.0, 0.12, 1.0), 1.0, snow); // a drop close to the lens is no thicker in the picture than the others
	p += side * VERTEX.x * broad + up * VERTEX.y * tall;
	v = VERTEX.xy;
	pale = mix(0.27, 0.85, snow) * smoothstep(1.5, 6.5, away);
	VERTEX = (VIEW_MATRIX * vec4(p, 1.0)).xyz;
}
void fragment() {
	float r = mix(1.0 - abs(v.x), 1.0 - smoothstep(0.35, 1.0, length(v)), weather.z);
	ALBEDO = mix(vec3(0.70, 0.76, 0.84), vec3(0.94, 0.96, 1.0), weather.z) * clamp(0.55 + above.g * 0.45, 0.0, 1.0);
	ALPHA = r * pale;
}

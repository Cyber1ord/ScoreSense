// The glow around the lamps, and the flashes of cameras in the crowd
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, skip_vertex_transform;
varying vec2 v;
varying float seen; // a lamp of the near roof right before the camera must not white out the pitch behind it
void vertex() {
	v = VERTEX.xy;
	vec4 m = VIEW_MATRIX * vec4((MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz, 1.0);
	seen = smoothstep(34.0, 60.0, length(m.xyz));
	m.xyz -= normalize(m.xyz) * 1.6;
	m.xy += VERTEX.xy * INSTANCE_CUSTOM.x;
	VERTEX = m.xyz;
}
void fragment() {
	float r = length(v), a = max(0.0, 1.0 - r), s = a * a * a * 0.55 + pow(max(0.0, 1.0 - r * 3.2), 2.0) * 0.8 + pow(max(0.0, 1.0 - abs(v.y) * 26.0), 2.0) * a * a * 0.35;
	ALBEDO = vec3(0.60, 0.79, 1.0) * s * s * seen;
	ALPHA = 1.0;
}

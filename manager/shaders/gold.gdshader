shader_type spatial;
// polished metal in a dark hall: it shows the lamps around it. The lamps are only thought of, no picture is needed for them
render_mode unshaded, cull_disabled;
uniform vec3 tint : source_color = vec3(1.0, 0.80, 0.38);
uniform vec3 deep : source_color = vec3(0.52, 0.27, 0.06);
uniform float dull = 0.0;
varying vec3 at;
varying vec3 way;
void vertex() {
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	way = (MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz;
}
float lamp(vec3 r, vec3 d, float a, float b) { return smoothstep(a, b, dot(r, normalize(d))); }
void fragment() {
	vec3 n = normalize(way), v = normalize(CAMERA_POSITION_WORLD - at);
	if (dot(n, v) < 0.0) n = -n;
	vec3 r = reflect(-v, n);
	float x = 0.24 + 0.26 * smoothstep(-0.5, 1.0, r.y) + 0.26 * smoothstep(-0.1, 1.0, r.z) * (0.75 + 0.25 * sin(r.y * 7.0 + 0.6));
	x += 0.55 * exp(-pow((r.y - 0.02) * 9.0, 2.0)) * smoothstep(-0.4, 0.5, r.z);                       // the edge of the stand, all the way round
	x += 1.35 * lamp(r, vec3(-0.62, 0.52, 0.58), 0.80, 0.93) + 0.95 * lamp(r, vec3(0.80, 0.34, 0.50), 0.86, 0.96);
	x += 0.75 * lamp(r, vec3(0.10, 0.98, 0.20), 0.88, 0.98) + 0.45 * lamp(r, vec3(-0.95, 0.05, -0.30), 0.84, 0.97);
	x *= mix(1.0, 0.72, smoothstep(0.1, -0.6, r.y));
	x = mix(x, 0.62, dull);
	float rim = pow(1.0 - clamp(dot(n, v), 0.0, 1.0), 4.0);
	vec3 c = mix(deep, tint, clamp(x * 1.15, 0.0, 1.0)) * (0.35 + 0.75 * min(x, 1.25));
	c += vec3(1.0, 0.95, 0.84) * (max(0.0, x - 0.95) * 0.75 + rim * 0.22);
	ALBEDO = c;
}

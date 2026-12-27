// How a figure is bent. One picture holds for every man (a row) where each of his 22 joints is, what his face does and how fast he runs; the match core writes it anew for every picture.
// The engine could do this itself, but it asks the phone to store every bent point first, for faces in many rounds: slow everywhere, and on some phones wrong.
uniform sampler2D crew : filter_nearest, repeat_disable; // 72 x 32
uniform sampler2D wear : filter_nearest, repeat_disable; // 8 x 32: skin and suit, boots and number, hair and curls, skin of the face, three with the shape of his face, his beard's colour
uniform int man = -1; // his row; -1: it comes with the instance
uniform sampler2D shapes : filter_nearest, repeat_disable; // face or hands: for every shape and every point that moves, how far it goes and how the light turns
uniform int moving = 0; // so many points move, they are the first ones
uniform int kinds = 0;
uniform int first = 0; // where its numbers begin among the twelve of the man

int row_of(float n) { return man < 0 ? int(n + 0.5) : man; }

void express(int row, int id, inout vec3 p, inout vec3 n) {
	if (id >= moving) { return; }
	vec3 dn = vec3(0.0);
	for (int k = 0; k < kinds; k++) {
		int i = first + k;
		vec4 four = texelFetch(crew, ivec2(66 + i / 4, row), 0);
		int r = i % 4;
		float much = r == 0 ? four.x : r == 1 ? four.y : r == 2 ? four.z : four.w;
		if (much > 0.002) {
			int at = (k * moving + id) * 2;
			p += texelFetch(shapes, ivec2(at % 256, at / 256), 0).xyz * much;
			dn += texelFetch(shapes, ivec2(at % 256 + 1, at / 256), 0).xyz * much;
		}
	}
	n = normalize(n + dn);
}

float hump(float x, float wide) { x /= wide; return exp(-x * x); }

// where a beard grows, on the picture that all heads share. kind: 1 all of it, 2 chin and lip, 3 lip only
float beard_at(vec2 uv, float kind) {
	float x = abs(uv.x - 0.5), y = uv.y;
	float lip = 1.0 - smoothstep(0.050, 0.070, x); // the moustache has a clear line below the nose, the cheeks a softer one
	float top = mix(0.400 - 0.118 * smoothstep(0.100, 0.192, x), 0.3755 + 0.10 * max(0.012 - x, 0.0), lip);
	float foot = 0.505 - 0.052 * smoothstep(0.06, 0.20, x);
	float on = smoothstep(top - mix(0.022, 0.006, lip), top + mix(0.044, 0.015, lip), y) * (1.0 - smoothstep(foot - 0.030, foot + 0.012, y)) * (1.0 - smoothstep(0.196, 0.232, x));
	float lips = 1.0 - smoothstep(0.90, 1.34, length(vec2(x / 0.048, (y - 0.4062) / 0.0118)));
	on *= 1.0 - lips;
	on *= 1.0 - lip * (1.0 - smoothstep(0.398, 0.412, y)) * (0.06 + 0.16 * (1.0 - smoothstep(0.002, 0.008, x))); // above the lip it is thinner than on the chin, most of all in the middle
	on *= 1.0 - 0.45 * (1.0 - smoothstep(0.010, 0.020, abs(x - 0.028))) * (1.0 - smoothstep(0.004, 0.012, abs(y - 0.427))); // thinner beside the tuft under the lip
	if (kind > 1.5) {
		// chin and lip: round below, and a thin bridge on both sides of the mouth
		float chin = 1.0 - smoothstep(0.62, 1.22, length(vec2(x / 0.058, (y - 0.452) / 0.050)));
		float above_ = (1.0 - smoothstep(0.040, 0.070, x)) * (1.0 - smoothstep(0.396, 0.420, y));
		float bridge = 0.75 * hump(x - 0.056, 0.012) * hump(y - 0.408, 0.026);
		on *= clamp(max(chin, above_) + bridge, 0.0, 1.0);
	}
	if (kind > 2.5) { on *= 1.0 - smoothstep(0.394, 0.404, y); }
	return on;
}

// everybody has a face of his own: jaw, length, nose, chin, brow, breadth, ears, cheeks and lips move a few millimetres. Metres in the figure as it was made
void mould(int row, inout vec3 p) {
	if (p.y < 1.53) { return; }
	vec4 a = texelFetch(wear, ivec2(4, row), 0), b = texelFetch(wear, ivec2(5, row), 0), c = texelFetch(wear, ivec2(6, row), 0);
	float up = smoothstep(1.54, 1.60, p.y), front = smoothstep(0.02, 0.09, p.z), tip = smoothstep(0.100, 0.135, p.z);
	float x = abs(p.x), jaw = hump(p.y - 1.606, 0.034) * smoothstep(-0.03, 0.05, p.z), nose = hump(p.y - 1.644, 0.017) * hump(p.x, 0.024) * tip;
	float ear = smoothstep(0.068, 0.080, x) * hump(p.y - 1.662, 0.040) * hump(p.z - 0.005, 0.035);
	float wide = 1.0 + (0.115 * a.x * jaw + 0.040 * b.y + 0.050 * c.z * hump(p.y - 1.650, 0.022) * front) * up + 0.26 * c.x * nose;
	p.z += 0.0075 * a.z * nose + 0.0030 * a.z * hump(p.y - 1.668, 0.012) * hump(p.x, 0.012) * front;
	p.z += (0.0070 * a.w * hump(p.y - 1.583, 0.016) * hump(p.x, 0.034) + 0.0042 * b.x * hump(p.y - 1.699, 0.011) * (1.0 - 0.4 * hump(p.x, 0.012)) + 0.0032 * c.w * hump(p.y - 1.614, 0.0105) * hump(p.x, 0.026)) * front;
	p.y -= 0.0085 * a.y * smoothstep(1.678, 1.590, p.y) * smoothstep(1.535, 1.580, p.y) * front;
	p.x *= wide;
	p.x += sign(p.x) * 0.0065 * c.y * ear;
}

// seen from the stand a loose shirt and a real head look too big for a small man: from there he is a little slimmer. Near by he is as he is
vec3 lean(int row, vec3 p, vec3 n, vec3 eye, float much) {
	vec3 him = vec3(texelFetch(crew, ivec2(0, row), 0).w, texelFetch(crew, ivec2(1, row), 0).w, texelFetch(crew, ivec2(2, row), 0).w);
	float k = smoothstep(16.0, 30.0, distance(him, eye));
	vec3 neck = vec3(0.0, 1.50, 0.0);
	float head = smoothstep(1.50, 1.57, p.y);
	return mix(p - n * much * k * (1.0 - head), neck + (p - neck) * (1.0 - 0.13 * k), head);
}

// held: for up to four joints the number of the joint, and behind the point how strongly it holds
void bend(int row, vec4 held, inout vec3 p, inout vec3 n, inout vec3 t, inout vec3 b) {
	vec4 joint = floor(held), much = (held - joint) * 1.0039216;
	ivec4 j = ivec4(joint + 0.5) * 3;
	vec4 x = texelFetch(crew, ivec2(j.x, row), 0) * much.x, y = texelFetch(crew, ivec2(j.x + 1, row), 0) * much.x, z = texelFetch(crew, ivec2(j.x + 2, row), 0) * much.x;
	if (much.y > 0.0) { x += texelFetch(crew, ivec2(j.y, row), 0) * much.y; y += texelFetch(crew, ivec2(j.y + 1, row), 0) * much.y; z += texelFetch(crew, ivec2(j.y + 2, row), 0) * much.y; }
	if (much.z > 0.0) { x += texelFetch(crew, ivec2(j.z, row), 0) * much.z; y += texelFetch(crew, ivec2(j.z + 1, row), 0) * much.z; z += texelFetch(crew, ivec2(j.z + 2, row), 0) * much.z; }
	if (much.w > 0.0) { x += texelFetch(crew, ivec2(j.w, row), 0) * much.w; y += texelFetch(crew, ivec2(j.w + 1, row), 0) * much.w; z += texelFetch(crew, ivec2(j.w + 2, row), 0) * much.w; }
	float side = dot(b, cross(n, t)) < 0.0 ? -1.0 : 1.0;
	p = vec3(dot(x, vec4(p, 1.0)), dot(y, vec4(p, 1.0)), dot(z, vec4(p, 1.0)));
	n = normalize(vec3(dot(x.xyz, n), dot(y.xyz, n), dot(z.xyz, n)));
	t = normalize(vec3(dot(x.xyz, t), dot(y.xyz, t), dot(z.xyz, t)));
	b = cross(n, t) * side;
}

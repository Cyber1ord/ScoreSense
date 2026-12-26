// How a figure is bent. One picture holds for every man (a row) where each of his 22 joints is, what his face does and how fast he runs; the match core writes it anew for every picture.
// The engine could do this itself, but it asks the phone to store every bent point first, for faces in many rounds: slow everywhere, and on some phones wrong.
uniform sampler2D crew : filter_nearest, repeat_disable; // 72 x 32
uniform sampler2D wear : filter_nearest, repeat_disable; // 4 x 32: skin and suit, boots and number, hair and curls, skin of the face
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

// Bare skin, eyes and mouth. Light goes on a little under the skin, red light the furthest, so the edge of every shadow is warm.
shader_type spatial;
render_mode unshaded, cull_back;
#include "light.gdshaderinc"
#include "crew.gdshaderinc"
uniform sampler2D colour : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : hint_default_black, filter_linear_mipmap_anisotropic, repeat_disable; // slope in red and green, gloss in blue
global uniform vec4 weather;
uniform float hairy = 0.0; // 1 on a head: there the fourth channel says how much is hair
uniform float sweat = 0.35;
uniform float depth = 1.0;
// Television lights a face from lower than the masts stand, otherwise the eyes lie in dark holes: the same four lamps, 32 degrees high, and a soft light from where the camera is
#define F1 face1
#define F2 face2
#define F3 face3
#define F4 face4
global uniform vec3 face1; // the same lamps, a little lower: under a high light the eyes would be black holes
global uniform vec3 face2;
global uniform vec3 face3;
global uniform vec3 face4;
varying float part;
varying float open; // how much sky this point sees
varying vec3 at;
varying vec3 own; // the same point in the figure as it was made: where the lids are
varying flat vec3 tone; // his skin against the photograph
varying flat vec4 beard; // its colour and how much of it
varying flat float kind;
uniform vec3 sleeve[6];
varying flat int extra;
varying flat float cut;
varying flat vec3 sleeve_;
varying flat vec3 boots_;
varying float arm;
varying flat vec3 hair; // makes the painted hair lighter or darker

void vertex() {
	part = COLOR.g * 10.0;
	open = part > 7.5 && part < 8.5 ? 0.62 : 0.18 + 0.82 * COLOR.r; // inside the mouth: measured with the mouth shut, so set by hand
	int row = row_of(INSTANCE_CUSTOM.x);
	tone = texelFetch(wear, ivec2(hairy > 0.5 ? 3 : 0, row), 0).rgb;
	hair = texelFetch(wear, ivec2(2, row), 0).rgb;
	express(row, VERTEX_ID, VERTEX, NORMAL);
	beard = vec4(0.0);
	if (hairy > 0.5) {
		beard = texelFetch(wear, ivec2(7, row), 0);
		kind = texelFetch(wear, ivec2(5, row), 0).z;
		if (part < 7.5) {
			VERTEX += NORMAL * 0.0052 * smoothstep(0.45, 1.0, beard.a) * beard_at(UV, kind);
		}
		float hairy_here = step(UV.y, 0.47) * clamp((textureLod(colour, UV, 4.0).a - 0.40) / 0.55, 0.0, 1.0) * step(part, 7.5);
		hairdo(row, hairy_here, VERTEX);
		mould(row, VERTEX);
	}
	extra = extras(row);
	cut = mod(texelFetch(wear, ivec2(3, row), 0).w, 8.0);
	arm = hairy < 0.5 ? along_arm(VERTEX) : 0.0;
	int suit_ = clamp(int(texelFetch(wear, ivec2(0, row), 0).a + 0.5), 0, 5);
	sleeve_ = sleeve[suit_];
	boots_ = texelFetch(wear, ivec2(1, row), 0).rgb;
	if (hairy < 0.5 && arm > 0.9) { VERTEX += NORMAL * ((extra & 32) != 0 && arm > 1.72 ? 0.0060 : arm_cloth(arm, extra, sleeve_, boots_).a * 0.0022); }
	if (hairy > 0.5 && (extra & 4) != 0) { VERTEX += NORMAL * 0.0030 * (1.0 - smoothstep(0.010, 0.019, abs(VERTEX.y - 1.7265 - 0.20 * VERTEX.z))) * step(1.66, VERTEX.y); }
	own = VERTEX;
	VERTEX = lean(row, VERTEX, NORMAL, CAMERA_POSITION_WORLD, 0.006);
	// what sleeve and shorts cover is a little thinner and is drawn a little further away: it never comes through the cloth
	float under_cloth = 0.0;
	if (hairy < 0.5) {
		float along = (abs(own.x) - 0.2104) * 2.521 - (own.y - 1.4281) * 2.429;
		under_cloth = own.y > 1.0 ? 1.0 - smoothstep(0.54, 0.68, along) : abs(own.x) < 0.3 ? smoothstep(0.595, 0.665, own.y) : 0.0;
		VERTEX -= NORMAL * 0.005 * under_cloth;
	}
	bend(row, CUSTOM0, VERTEX, NORMAL, TANGENT, BINORMAL);
	at = VERTEX;
	VERTEX += normalize(VERTEX - CAMERA_POSITION_WORLD) * 0.055 * under_cloth;
}

vec3 under(vec3 n, vec3 l, vec3 bleed) { return clamp((dot(n, l) + bleed) / ((1.0 + bleed) * (1.0 + bleed)), 0.0, 1.0); }

float shine(vec3 n, vec3 v, vec3 l, float tight) {
	vec3 h = normalize(v + l);
	float nh = max(dot(n, h), 0.0), f = 0.04 + 0.96 * pow(1.0 - max(dot(v, h), 0.0), 5.0);
	return (pow(nh, tight) * (tight + 8.0) * 0.040 * 0.65 + pow(nh, tight * 4.0) * (tight * 4.0 + 8.0) * 0.040 * 0.35) * f * clamp(dot(n, l) * 4.0, 0.0, 1.0);
}

float dice_(vec2 p) { vec3 a = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); a += dot(a, a.yzx + 33.33); return fract((a.x + a.y) * a.z); }
float grain(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(dice_(i), dice_(i + vec2(1.0, 0.0)), f.x), mix(dice_(i + vec2(0.0, 1.0)), dice_(i + vec2(1.0, 1.0)), f.x), f.y); }

vec3 n0_out(vec3 n0, mat3 m) { return m * n0; }

void fragment() {
	if (FOR_SHADOW) {
		ALBEDO = NEARNESS(at);
	} else {
		vec4 c = texture(colour, UV);
		vec3 r = texture(relief, UV).rgb;
		float eye = step(8.5, part), mouth = step(7.5, part) * (1.0 - eye);
		vec2 s = (r.xy * 2.0 - 1.0) * depth * (1.0 - eye) * (1.0 + 0.8 * show * (1.0 - hairy));
		// the clear front of the eye stands out further than the ball, so the lamps show above the pupil
		vec2 e = (UV - vec2(0.2633, 0.9323)) / 0.0215;
		s += e * vec2(1.0, 1.0) * 0.36 * eye * (1.0 - smoothstep(0.95, 1.25, length(e)));
		// near by: pores and the fine lines between them, as slopes; from further away they are only gloss
		float close = (1.0 - max(eye, mouth)) * clamp(1.6 - fwidth(UV.y) * 900.0, 0.0, 1.0), pore = 0.5, blotch = 0.5;
		if (close > 0.01) {
			vec2 g = UV * (hairy > 0.5 ? 430.0 : 620.0);
			pore = grain(g) * 0.6 + grain(g * 2.1 + 17.0) * 0.4;
			blotch = grain(UV * 23.0) * 0.6 + grain(UV * 61.0 + 5.0) * 0.4;
			s += (vec2(grain(g + vec2(0.45, 0.0)) * 0.6 + grain(g * 2.1 + vec2(17.95, 17.0)) * 0.4, grain(g + vec2(0.0, 0.45)) * 0.6 + grain(g * 2.1 + vec2(17.0, 17.95)) * 0.4) - pore) * 0.42 * close;
		}
		vec3 n0 = normalize(NORMAL), nv = normalize(n0 + TANGENT * s.x + BINORMAL * s.y);
		mat3 out_of_view = mat3(INV_VIEW_MATRIX);
		vec3 n = out_of_view * nv, soft_n = normalize(out_of_view * mix(n0, nv, 0.55)), v = out_of_view * VIEW;
		// a hairline is no line: single hairs stand before it and skin shows between the first ones. The wide mask is the same picture, seen small
		float grown = clamp((c.a - 0.251) / 0.749, 0.0, 1.0), on_head = hairy * step(UV.y, 0.47) * (1.0 - max(eye, mouth));
		float cover = hairy * smoothstep(0.25, 0.75, grown); // a body has no hair painted on it: there it would colour the arms
		vec3 bare = c.rgb * tone, strands = c.rgb * hair;
		if (on_head > 0.5 && close > 0.01) {
			vec4 soft = textureLod(colour, UV, 5.3);
			float broad = clamp((soft.a - 0.251) / 0.749, 0.0, 1.0);
			float strand = grain(vec2(UV.x * 980.0 + UV.y * 330.0, UV.y * 88.0 - UV.x * 40.0)) * 0.55 + grain(vec2(UV.x * 1500.0 - UV.y * 520.0, UV.y * 130.0)) * 0.45;
			float wander = grain(UV * vec2(34.0, 26.0) + tone.x * 40.0) - 0.5; // the line itself goes up and down
			float ragged = smoothstep(-0.30, 0.30, broad - 0.52 + (0.5 - strand) * 1.1 + wander * 0.30);
			float zone = smoothstep(0.03, 0.22, broad) * (1.0 - smoothstep(0.80, 0.99, broad));
			cover = mix(cover, ragged, zone * close);
			// where the picture has skin the hair takes its colour from the man, and the other way round
			vec3 dark_hair = mix(beard.rgb, soft.rgb * hair, 0.55) * (1.15 + 0.7 * strand);
			strands = mix(strands, mix(dark_hair, strands, smoothstep(0.55, 0.98, grown)), close);
			bare = mix(bare, bare * vec3(0.90, 0.88, 0.88), smoothstep(0.05, 0.6, broad) * close); // the shadow of the hair on the skin
		}
		// the cut: 1 short at the sides, 2 a crop all over, 3 the top bleached
		float x_side = abs(UV.x - 0.5);
		if (cut > 0.5 && on_head > 0.5) {
			float low_ = smoothstep(0.13, 0.31, UV.y) * smoothstep(0.10, 0.17, x_side);
			if (cut < 1.5) { cover *= 1.0 - 0.80 * low_; }
			else if (cut < 2.5) { cover *= 0.66 - 0.36 * low_; }
			else if (cut < 3.5) { strands = mix(strands, vec3(0.62, 0.47, 0.25) * (0.45 + 1.1 * clamp(dot(c.rgb, vec3(3.2)), 0.0, 1.0)), 1.0 - smoothstep(0.12, 0.24, UV.y)); }
		}
		vec3 a = mix(mix(bare, strands, cover), c.rgb * mix(1.0, 0.80, eye), max(eye, mouth));
		float is_hair = cover * on_head;
		if (part < 7.5) {
			// blood under the skin: nose, cheeks and ears are redder, and no skin has one colour
			float x_ = abs(UV.x - 0.5), warm = hairy * (hump(x_, 0.030) * hump(UV.y - 0.345, 0.028) * 0.8 + hump(x_ - 0.090, 0.040) * hump(UV.y - 0.345, 0.035) + hump(x_ - 0.255, 0.035) * hump(UV.y - 0.350, 0.055) * 0.9);
			a *= mix(vec3(1.0), vec3(1.04, 0.95, 0.94), warm * (1.0 - is_hair) * smoothstep(0.25, 0.95, tone.y));
			a *= mix(vec3(1.0), mix(vec3(0.93, 0.90, 0.89), vec3(1.05, 1.06, 1.07), blotch) * (0.94 + 0.12 * pore), close * (1.0 - is_hair));
			// the lashes: a dark line on the edge of the upper lid, a faint one below
			vec2 q = vec2((x_ - 0.0645) / 0.0345, (UV.y - 0.2832) / 0.0112);
			float ring = length(q), up = smoothstep(0.35, -0.35, q.y);
			a *= 1.0 - hairy * hump(ring - 1.0, 0.13) * mix(0.16, 0.62, up) * (1.0 - 0.85 * smoothstep(0.55, 0.95, abs(q.x)));
		}
		a = mix(a, a * vec3(1.03, 0.99, 0.96), mouth);
		// the upper lid and the lashes throw a shadow on the ball, and in the corners it is darker
		vec2 ball = vec2(abs(own.x) - 0.0324, own.y - 1.6861);
		float lid = (1.0 - 0.62 * smoothstep(-0.0012, 0.0036, ball.y)) * (1.0 - 0.36 * smoothstep(0.0070, 0.0130, abs(ball.x))) * (1.0 - 0.22 * smoothstep(-0.0025, -0.0052, ball.y));
		a *= mix(vec3(1.0), vec3(lid, lid * mix(0.95, 1.0, lid), lid * mix(0.92, 1.0, lid)), eye);
		float fab = 0.0;
		if (extra != 0) {
			vec4 on_ = arm > 0.0 ? arm_cloth(arm, extra, sleeve_, boots_) : vec4(0.0);
			if (hairy > 0.5 && (extra & 4) != 0 && own.y > 1.66) { on_ = vec4((extra & 16) != 0 ? vec3(0.020) : vec3(0.80), 1.0 - smoothstep(0.0125, 0.0145, abs(own.y - 1.7265 - 0.20 * own.z))); }
			fab = on_.a;
			a = mix(a, on_.rgb, fab);
			is_hair *= 1.0 - fab;
		}
		float bristle = 0.0;
		if (beard.a > 0.02 && part < 7.5) {
			// short hairs that lie downwards; from further away only how dense they are
			float lean_ = (UV.x - 0.5) * 1.1;
			vec2 g = vec2(UV.x - lean_ * (UV.y - 0.40), UV.y) * vec2(560.0, 150.0), g2 = g * vec2(0.57, 0.71) + 31.0;
			float near = clamp(1.7 - fwidth(g.x) * 1.3, 0.0, 1.0);
			float h1 = grain(g), h2 = grain(g2), patchy = 0.30 + 0.40 * grain(UV * 74.0);
			float hairs = mix(0.5, h1 * 0.6 + h2 * 0.4, near);
			// locks: the hairs stand together in small bunches, and the edge is as ragged as they are
			float lock = grain(g * vec2(0.17, 0.34) + 9.0), fray = grain(UV * vec2(150.0, 105.0) + 3.0) - 0.5;
			float on = beard_at(UV + vec2(0.0, 0.007 * fray * smoothstep(0.045, 0.080, abs(UV.x - 0.5))), kind);
			// the edge is where fewer hairs grow, not a line: a hair stands wherever its own number is below how dense it is here
			float dense = on * mix(0.55 + 0.62 * patchy, 1.05, smoothstep(0.35, 0.9, beard.a)) * (0.55 + 0.75 * beard.a);
			float stands = mix(dense, smoothstep(-0.46, 0.40, dense - hairs) * smoothstep(0.02, 0.30, dense), 0.88 * near + 0.0);
			bristle = clamp(stands * mix(0.42, 0.82, smoothstep(0.10, 0.85, beard.a)), 0.0, 1.0);
			// a hair shows its light side or its dark one; between the locks it is dark, and black hair is never quite black
			float shown = mix(0.36, h1 * h1, near), body = mix(0.82, 1.14, lock);
			vec3 tint = max(beard.rgb, vec3(0.050, 0.038, 0.030));
			vec3 stub = mix(a * vec3(0.44, 0.44, 0.48), mix(tint * (0.45 + 2.1 * shown) * body + vec3(0.062, 0.054, 0.048) * shown * h2 * near * body, a, 0.10), smoothstep(0.15, 0.60, beard.a));
			a = mix(a, stub, bristle);
		}
		vec3 bleed = mix(vec3(0.27, 0.13, 0.08), vec3(0.02), max(max(eye, mouth), fab));
		float sun = sun_at(at, out_of_view * n0, 0.014, FRAGCOORD.xy);
		sun = mix(sun, 1.0, 0.62 * show * hairy); // no hard line of a shadow across a face that is looked at from near
		vec3 lit = pow(vec3(sun), mix(vec3(0.55, 0.9, 1.0), vec3(1.0), max(eye, mouth)));
		float hid = mix(1.0, open, 0.45);
		vec3 light = C1 * 0.86 * lit * vec3(under(soft_n, F1, bleed).r, under(n, F1, bleed).gb) * mix(1.0, open, 0.30);
		light += (C2 * under(n, F2, bleed) + C3 * under(n, F3, bleed) + C4 * under(n, F4, bleed)) * hid * 0.95;
		light += vec3(0.31, 0.298, 0.283) * (1.0 + 1.1 * show) * under(soft_n, normalize(v + vec3(0.0, 0.25, 0.0)), bleed) * mix(1.0, open, 0.55);
		// light from below comes back from shirt and grass: without it the lower side of the upper lip is a black line
		float lips = hairy * (1.0 - smoothstep(0.055, 0.085, abs(UV.x - 0.5))) * (1.0 - smoothstep(0.012, 0.030, abs(UV.y - 0.404)));
		light += vec3(0.46, 0.36, 0.32) * lips * max(0.15 - soft_n.y, 0.0);
		vec3 dark = mix(vec3(mix(open * open, open, 0.5)), vec3(open), vec3(0.95, 0.70, 0.60)); // light that has been from skin to skin is red
		light += sky_light(n) * 0.9 * dark;
		// into the mouth the light falls from the front, through the opening: it reaches the teeth, hardly the tongue, and not the throat
		float upper = abs(length(UV - vec2(0.0097, 0.8130)) - 0.1190), lower = abs(length(UV - vec2(0.1443, 0.8130)) - 0.1290);
		float front = step(0.72, UV.y) * step(UV.y, 0.905) * max(step(0.075, UV.x) * (1.0 - smoothstep(0.012, 0.022, upper)), step(UV.x, 0.062) * (1.0 - smoothstep(0.012, 0.022, lower)));
		light = mix(light, vec3(1.02, 0.98, 0.93) * (0.40 + 0.60 * max(dot(n, v), 0.0)) * mix(0.17, 1.38, front), mouth);
		vec3 col = a * light;
		r.b *= (1.0 - bristle) * mix(1.0, 0.55 + 0.9 * pore, close);
		float gloss = (1.0 - 0.85 * fab) * (1.0 - 0.7 * bristle) * (1.0 - 0.6 * is_hair) * mix((0.25 + r.b * 1.1) * (0.55 + sweat + 0.7 * weather.x), 1.0, eye) * mix(1.0, 0.9, mouth), tight = mix(mix(18.0, 34.0, r.b), 420.0, eye);
		vec3 spark = C1 * sun * shine(n, v, F1, tight) + (C2 * shine(n, v, F2, tight) + C3 * shine(n, v, F3, tight) + C4 * shine(n, v, F4, tight)) * hid;
		// the photographer's lamp beside the camera: a small bright window in the eye, a soft shine on brow, nose and cheekbone
		vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), v)), near_lamp = normalize(v - right * 0.42 + vec3(0.0, 0.40, 0.0));
		vec3 nh = normalize(v + near_lamp);
		spark += vec3(1.0, 0.98, 0.95) * (eye * 0.42 * smoothstep(0.9925, 0.9965, dot(normalize(n0_out(n0, out_of_view)), nh)) + (1.0 - max(eye, mouth)) * 0.040 * (0.4 + 1.2 * r.b) * pow(max(dot(n, nh), 0.0), 22.0));
		float edge = pow(1.0 - max(dot(n, v), 0.0), 4.0);
		vec3 mirror = glint(reflect(-v, n), mix(6.5, 2.0, eye));
		col += spark * gloss + mirror * open * open * mix((0.02 + 0.16 * edge) * gloss, 0.05 + 0.30 * edge, eye);
		col += edge_light(n, v) * (0.10 + 0.55 * a) * (1.0 - max(eye, mouth)) * open + a * spark * show * 1.4 * (1.0 - max(eye, mouth));
		ALBEDO = film(col);
	}
}

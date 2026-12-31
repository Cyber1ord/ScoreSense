// The hair itself is in the picture of the head. This only breaks its outline: at the edge of the head single hairs stand up, in nine thin layers.
shader_type spatial;
render_mode unshaded, cull_back;
#include "light.gdshaderinc"
#include "crew.gdshaderinc"
uniform sampler2D colour : source_color, filter_linear_mipmap, repeat_disable;
uniform float long = 0.0075; // metres
uniform float fine = 620.0; // hairs across the picture
varying float level;
varying float open;
varying vec3 at;
varying flat vec3 dye;
varying flat float curl; // 0 straight, 1 tight curls

vec2 dice(vec2 p) { vec3 a = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); a += dot(a, a.yzx + 33.33); return fract((a.xx + a.yz) * a.zy); }

void vertex() {
	int row = row_of(INSTANCE_CUSTOM.x);
	vec4 own = texelFetch(wear, ivec2(2, row), 0);
	dye = own.rgb;
	curl = own.a;
	open = COLOR.r;
	level = COLOR.b;
	vec3 lie = normalize(NORMAL + vec3(0.0, -0.55, -0.15) * level * (1.0 - curl));
	VERTEX += lie * long * (level - 0.04) * smoothstep(0.05, 0.75, COLOR.g);
	hairdo(row, clamp((textureLod(colour, UV, 4.0).a - 0.40) / 0.55, 0.0, 1.0), VERTEX);
	mould(row, VERTEX);
	VERTEX = lean(row, VERTEX, NORMAL, CAMERA_POSITION_WORLD, 0.0);
	bend(row, CUSTOM0, VERTEX, NORMAL, TANGENT, BINORMAL);
	at = VERTEX;
}

void fragment() {
	if (FOR_SHADOW) {
		if (level > 0.7) { discard; }
		ALBEDO = NEARNESS(at);
	} else {
		vec4 t = texture(colour, UV);
		vec2 g = UV * vec2(fine, fine * 0.92);
		g += (dice(floor(g / 6.0)) - 0.5) * level * mix(1.1, 2.4, curl);
		vec2 id = floor(g), p = fract(g) - 0.5, d = dice(id);
		p -= (d - 0.5) * 0.4;
		p.y *= mix(0.42, 1.0, curl);
		float grow = smoothstep(0.12, 0.80, (t.a - 0.251) / 0.749); // towards the hairline fewer and shorter hairs, not a hard edge
		float rim = 1.0 - smoothstep(0.30, 0.62, abs(dot(normalize(NORMAL), VIEW))); // only where the head turns away from us
		grow *= rim;
		if (grow < 0.05 || d.y > grow * 1.15 || level > (d.x * 0.7 + 0.3) * grow || dot(p, p) > 0.34 * (1.1 - level)) { discard; }
		mat3 out_of_view = mat3(INV_VIEW_MATRIX);
		vec3 n = out_of_view * normalize(NORMAL), v = out_of_view * VIEW;
		float sun = sun_at(at, n, 0.014, FRAGCOORD.xy), deep = mix(0.75, 1.05, level);
		vec4 nl = clamp((vec4(dot(n, M1), dot(n, M2), dot(n, M3), dot(n, M4)) + 0.35) / 1.35, 0.0, 1.0);
		vec3 light = C1 * nl.x * sun + (C2 * nl.y + C3 * nl.z + C4 * nl.w) * open + sky_light(n) * open;
		vec3 h = normalize(v + M1), h3 = normalize(v + M3), h4 = normalize(v + M4);
		vec3 gleam = C1 * sun * pow(max(dot(n, h), 0.0), 20.0) + C3 * pow(max(dot(n, h3), 0.0), 20.0) + C4 * pow(max(dot(n, h4), 0.0), 20.0);
		ALBEDO = film(t.rgb * dye * light * deep * (0.86 + 0.28 * d.x) + gleam * 0.030 * level * (0.3 + 3.0 * t.rgb) + edge_light(n, v) * (0.10 + 1.4 * t.rgb * dye) * open);
	}
}

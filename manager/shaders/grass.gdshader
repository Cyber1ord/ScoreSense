// The pitch: mown in bands, worn in front of the goals, white lines. It fills most of the screen, so every step here is counted:
// the lines and the worn places come out of one small picture (ground/marks.png, one quarter of the pitch), the light of the lamps is added up per corner
shader_type spatial;
render_mode unshaded;
// how it is mown, and whether it rains: stadium.gd puts the numbers in, so that the phone never has to ask
#define CUT 0
#define WET 0
#include "res://shaders/light.gdshaderinc"
uniform sampler2D blades : hint_default_black, filter_linear_mipmap, repeat_enable;
uniform sampler2D again : hint_default_black, filter_linear_mipmap, repeat_enable; // the same blades, larger and turned: nobody sees that they repeat
uniform sampler2D blots : hint_default_black, filter_linear_mipmap, repeat_enable;
uniform sampler2D marks : hint_default_white, filter_linear, repeat_disable; // r: how far to the middle of the nearest line, in half metres. g: how worn. b: which way the line runs
uniform vec3 green = vec3(1.0);
global uniform vec4 weather;
varying vec3 at;
varying flat vec3 first;
varying flat vec3 rest;

float band(float x) { return clamp((0.25 - abs(fract(x) - 0.5)) * 44.0, -1.0, 1.0); }

void vertex() {
	at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	first = 1.75 * C1 * M1.y;
	rest = 1.75 * (C2 * M2.y + C3 * M3.y + C4 * M4.y + UP);
}

void fragment() {
	vec2 p = at.xz, q = abs(p);
	vec3 e = at - CAMERA_POSITION_WORLD;
	float far = length(e);
	e /= far;
	mediump vec3 fine = texture(blots, p * 0.121 + 0.4).rgb;
	mediump vec2 wide = texture(blots, p * 0.0173).rg;
	mediump vec3 b = texture(blades, p * 0.93).rgb * 0.62 + texture(again, vec2(p.y, -p.x) * 0.37 + 0.31).rgb * 0.38;
	vec3 m = textureLod(marks, q * vec2(0.01712329, 0.025), 0.0).rgb;
	mediump vec3 g = mix(vec3(0.104, 0.122, 0.046), vec3(0.134, 0.154, 0.058), clamp(wide.r * 1.5 - 0.25 + (fine.r - 0.5) * 0.7, 0.0, 1.0));
#if CUT == 0
	float mown = band(p.x / 10.5 + 0.25 + (fine.g - 0.5) * 0.022) * (0.025 - 0.095 * e.z) + band(p.y / 11.33 + 0.75 + (fine.r - 0.5) * 0.022) * (0.016 + 0.08 * e.x);
#elif CUT == 1
	float mown = band(p.x / 11.0 + 0.25 + (fine.g - 0.5) * 0.02) * (0.030 - 0.12 * e.z); // bands across the pitch
#elif CUT == 2
	float mown = band(p.y / 13.6 + 0.75 + (fine.r - 0.5) * 0.02) * (0.05 + 0.05 * abs(e.x)); // along it
#elif CUT == 3
	float mown = band(p.x / 11.0 + 0.25) * band(p.y / 11.33 + 0.75) * 0.075; // a chess board
#elif CUT == 4
	float mown = band((p.x + p.y) / 14.0 + (fine.g - 0.5) * 0.02) * 0.065; // slanting
#elif CUT == 5
	float mown = band(length(p) / 12.0 + (fine.g - 0.5) * 0.02) * 0.065; // rings around the middle
#endif
	g *= (1.0 + mown) * (0.86 + 0.28 * wide.g) * (0.90 + 0.20 * fine.b) * green * (1.0 - 0.16 * weather.x);
	mediump float worn = smoothstep(0.42, 1.05, m.g + (fine.g - 0.5) * 0.9 + (fine.b - 0.5) * 0.5) * 0.55;
	g = mix(g, vec3(0.150, 0.138, 0.060), worn) * (0.22 + 1.56 * b);
	float d = m.r * 0.5, w = dot(fwidth(p), vec2(m.b, sqrt(max(0.0, 1.0 - m.b * m.b)))) + 0.001; // how broad a point of the screen is across the line
	mediump float white = clamp((0.062 - d) / w + 0.5, 0.0, 1.0) * min(1.0, 0.13 / w + 0.22);
	g = mix(g, vec3(0.80, 0.83, 0.78) * (0.50 + b.g), white * (0.93 - 0.35 * smoothstep(0.55, 0.95, fine.b) - worn * 0.4));
	mediump float low = 1.0 - abs(e.y);
	low *= low;
	g += low * low * vec3(0.012, 0.020, 0.011) * (0.3 + 1.4 * b.g);
	float sun = sun_on_grass(at, FRAGCOORD.xy);
	vec3 light = first * sun + rest;
	// light from the boards on the grass beside them, and the way behind them: a green border first, then stone
#if WET
	{ // wet: the stands and the lamps shine in it
		vec3 up = normalize(vec3((fine.r - 0.5) * 0.16, 1.0, (fine.g - 0.5) * 0.16));
		g += glint(reflect(e, up), 3.5) * weather.x * (0.05 + 0.55 * low * low * low) * (0.35 + b.g) * 0.16 * smoothstep(0.35, 0.65, wide.g * 0.6 + fine.b * 0.5);
	}
#endif
	float rim = min(min(38.6 - q.y, 57.2 - q.x), (92.8 - q.x - q.y) * 0.71);
	vec3 c = g * (1.10 - min(dot(p, p) * 0.000075, 0.30)) * light + vec3(0.007, 0.026, 0.014) * exp(-max(rim, 0.0) * 0.85);
	if (rim < 0.12) {
		vec3 way = mix(vec3(0.030, 0.060, 0.034), vec3(0.068, 0.070, 0.074), smoothstep(-2.3, -2.5, rim)) * (0.80 + 0.34 * fine.b + 0.10 * wide.r);
		c = mix(c, way * light + 0.006, smoothstep(0.0, -0.12, rim));
	}
	ALBEDO = film(far_away(c * (1.0 - 0.34 * show), far));
}

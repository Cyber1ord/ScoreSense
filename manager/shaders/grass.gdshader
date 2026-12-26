// The pitch: mown in bands, worn in front of the goals, white lines. It fills most of the screen, so every step here is counted:
// the lines and the worn places come out of one small picture (ground/marks.png, one quarter of the pitch), the light of the lamps is added up per corner
shader_type spatial;
render_mode unshaded;
#include "light.gdshaderinc"
uniform sampler2D blades : hint_default_black, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D again : hint_default_black, filter_linear_mipmap, repeat_enable; // the same blades, larger and turned: nobody sees that they repeat
uniform sampler2D blots : hint_default_black, filter_linear_mipmap, repeat_enable;
uniform sampler2D marks : hint_default_white, filter_linear, repeat_disable; // r: how far to the middle of the nearest line, in half metres. g: how worn. b: which way the line runs
uniform int cut = 0; // how it is mown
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
	float mown = band(p.x / 10.5 + 0.25 + (fine.g - 0.5) * 0.022) * (0.025 - 0.095 * e.z) + band(p.y / 11.33 + 0.75 + (fine.r - 0.5) * 0.022) * (0.016 + 0.08 * e.x);
	mediump vec3 g = mix(vec3(0.056, 0.080, 0.032), vec3(0.074, 0.101, 0.040), clamp(wide.r * 1.5 - 0.25 + (fine.r - 0.5) * 0.7, 0.0, 1.0));
	if (cut == 1) { mown = band(p.x / 11.0 + 0.25 + (fine.g - 0.5) * 0.02) * (0.030 - 0.12 * e.z); } // bands across the pitch
	else if (cut == 2) { mown = band(p.y / 13.6 + 0.75 + (fine.r - 0.5) * 0.02) * (0.05 + 0.05 * abs(e.x)); } // along it
	else if (cut == 3) { mown = band(p.x / 11.0 + 0.25) * band(p.y / 11.33 + 0.75) * 0.075; } // a chess board
	else if (cut == 4) { mown = band((p.x + p.y) / 14.0 + (fine.g - 0.5) * 0.02) * 0.065; } // slanting
	else if (cut == 5) { mown = band(length(p) / 12.0 + (fine.g - 0.5) * 0.02) * 0.065; } // rings around the middle
	g *= (1.0 + mown) * (0.86 + 0.28 * wide.g) * (0.90 + 0.20 * fine.b) * green * (1.0 - 0.16 * weather.x);
	mediump float worn = smoothstep(0.42, 1.05, m.g + (fine.g - 0.5) * 0.9 + (fine.b - 0.5) * 0.5) * 0.55;
	g = mix(g, vec3(0.075, 0.070, 0.030), worn) * (0.22 + 1.56 * b);
	float d = m.r * 0.5, w = dot(fwidth(p), vec2(m.b, sqrt(max(0.0, 1.0 - m.b * m.b)))) + 0.001; // how broad a point of the screen is across the line
	mediump float white = clamp((0.062 - d) / w + 0.5, 0.0, 1.0) * min(1.0, 0.13 / w + 0.22);
	g = mix(g, vec3(0.60, 0.64, 0.61) * (0.50 + b.g), white * (0.93 - 0.35 * smoothstep(0.55, 0.95, fine.b) - worn * 0.4));
	if (weather.y > 0.01) { // snow lies in patches; the lines have been swept
		mediump float lies = smoothstep(0.34, 0.62, wide.r * 0.45 + fine.r * 0.35 + b.g * 0.35) * smoothstep(0.16, 0.42, d) * weather.y;
		g = mix(g, vec3(0.50, 0.54, 0.60) * (0.70 + 0.5 * b.g), lies);
	}
	mediump float low = 1.0 - abs(e.y);
	low *= low;
	g += low * low * vec3(0.012, 0.020, 0.011) * (0.3 + 1.4 * b.g);
	float sun = sun_at(at, vec3(0.0, 1.0, 0.0), 0.022, FRAGCOORD.xy);
	vec3 light = first * sun + rest;
	// light from the boards on the grass beside them, and the way behind them: a green border first, then stone
	if (weather.x > 0.01) { // wet: the stands and the lamps shine in it
		vec3 up = normalize(vec3((fine.r - 0.5) * 0.16, 1.0, (fine.g - 0.5) * 0.16));
		g += glint(reflect(e, up), 3.5) * weather.x * (0.05 + 0.55 * low * low * low) * (0.35 + b.g) * 0.16 * smoothstep(0.35, 0.65, wide.g * 0.6 + fine.b * 0.5);
	}
	float rim = min(min(38.6 - q.y, 57.2 - q.x), (92.8 - q.x - q.y) * 0.71);
	vec3 c = g * (1.10 - min(dot(p, p) * 0.000075, 0.30)) * light + vec3(0.007, 0.026, 0.014) * exp(-max(rim, 0.0) * 0.85);
	if (rim < 0.12) {
		vec3 way = mix(vec3(0.030, 0.060, 0.034), vec3(0.068, 0.070, 0.074), smoothstep(-2.3, -2.5, rim)) * (0.80 + 0.34 * fine.b + 0.10 * wide.r);
		c = mix(c, way * light + 0.006, smoothstep(0.0, -0.12, rim));
	}
	ALBEDO = film(far_away(c, far));
}

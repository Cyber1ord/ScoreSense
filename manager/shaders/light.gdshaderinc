// The light of a match, worked out in one go for every material: at night four masts of floodlights and the glow of the stands,
// by day the sun as the first of the four, the sky, and the shadow of the stadium roof. light.gd sets it.
// The engine's own lamps with shadows add their light wrongly in this renderer (after the picture is already made for the screen), so we do it ourselves.
global uniform sampler2D shade_map : filter_nearest, repeat_disable; // seen from the brightest mast: how near to it is the first thing it meets
global uniform mat4 shade_from; // from a place in the stadium to that picture (x, y = where, z = how near, 0 to 1)
global uniform sampler2D around : filter_linear_mipmap, repeat_enable; // the stadium all around, for glints
global uniform float exposure;
global uniform float show; // 1 = a close picture as television shows a goal: the lamps behind him draw a bright edge around him, and what lies behind is darker
global uniform vec4 haze; // colour of the night air
global uniform vec2 haze_span; // metres from the camera: from where it begins to where nothing else is seen

global uniform vec3 lamp1; // from where the light comes
global uniform vec3 lamp2;
global uniform vec3 lamp3;
global uniform vec3 lamp4;
global uniform vec3 shine1; // how strong it is, and its colour
global uniform vec3 shine2;
global uniform vec3 shine3;
global uniform vec3 shine4;
global uniform vec3 above; // the light of the sky, and what the grass gives back
global uniform vec3 below;
global uniform vec4 roof; // half as long and half as wide as the opening in it, how high, and 1 = the sun shines
#define M1 lamp1
#define M2 lamp2
#define M3 lamp3
#define M4 lamp4
#define C1 shine1
#define C2 shine2
#define C3 shine3
#define C4 shine4
#define UP above
#define DOWN below

// the first four lie far apart: where they agree there is no edge of a shadow, and the other eight are not asked
const vec2 DISC[12] = {vec2(-0.840, -0.074), vec2(0.185, -0.893), vec2(0.962, -0.195), vec2(-0.203, 0.621), vec2(0.519, 0.767), vec2(-0.326, -0.406), vec2(-0.696, 0.457), vec2(0.473, -0.480), vec2(0.507, 0.064), vec2(0.896, 0.412), vec2(-0.322, -0.933), vec2(-0.792, -0.598)};

// by day: does the sun reach this place, or is the roof in its way? A row of glass panes in the roof lets stripes of light through
float roof_at(vec3 at) {
	if (roof.w < 0.5) { return 1.0; }
	vec2 q = at.xz + lamp1.xz / lamp1.y * (roof.z - at.y), a = abs(q) - roof.xy + 16.0;
	float d = length(max(a, 0.0)) + min(max(a.x, a.y), 0.0) - 16.0; // metres in from the edge of the roof
	if (d < -0.4) { return 1.0; }
	float along = a.x > a.y ? q.y : q.x, beam = abs(fract(along / 7.6) - 0.5) * 7.6;
	float pane = smoothstep(5.0, 5.4, d) * (1.0 - smoothstep(8.6, 9.0, d)) * (1.0 - smoothstep(3.25, 3.55, beam));
	return 1.0 - smoothstep(-0.35, 0.35, d) * (1.0 - 0.80 * pane);
}

// how much of the brightest mast, or of the sun, reaches this place: 1 all, 0 none. soft = metres
float sun_at(vec3 at, vec3 n, float soft, vec2 pixel) {
	float open_sky = roof_at(at);
	if (open_sky < 0.02) { return 0.0; }
	vec3 p = (shade_from * vec4(at + n * 0.014, 1.0)).xyz;
	if (min(p.x, p.y) < 0.0 || max(p.x, p.y) > 1.0) { return open_sky; }
	float a = fract(52.9829189 * fract(dot(pixel, vec2(0.06711056, 0.00583715)))) * 6.2832;
	mat2 turn = mat2(vec2(cos(a), sin(a)), vec2(-sin(a), cos(a))) * (soft * length(shade_from[0].xyz + vec3(0.0)));
	float s = 0.0;
	for (int i = 0; i < 4; i++) { s += step(textureLod(shade_map, p.xy + turn * DISC[i], 0.0).r, p.z + 0.0030); }
	if (s < 0.5) { return 0.0; }
	if (s > 3.5) { return open_sky; }
	for (int i = 4; i < 12; i++) { s += step(textureLod(shade_map, p.xy + turn * DISC[i], 0.0).r, p.z + 0.0030); }
	return s / 12.0 * open_sky;
}

// the same for the pitch, which fills most of the picture: two looks where all is light or all is dark, four more only at the edge of a shadow
float sun_on_grass(vec3 at, vec2 pixel) {
	float open_sky = roof_at(at);
	if (open_sky < 0.02) { return 0.0; }
	vec3 p = (shade_from * vec4(at + vec3(0.0, 0.014, 0.0), 1.0)).xyz;
	if (min(p.x, p.y) < 0.0 || max(p.x, p.y) > 1.0) { return open_sky; }
	float a = fract(52.9829189 * fract(dot(pixel, vec2(0.06711056, 0.00583715)))) * 6.2832;
	mat2 turn = mat2(vec2(cos(a), sin(a)), vec2(-sin(a), cos(a))) * (0.022 * length(shade_from[0].xyz));
	float s = step(textureLod(shade_map, p.xy + turn * DISC[0], 0.0).r, p.z + 0.0030) + step(textureLod(shade_map, p.xy + turn * DISC[2], 0.0).r, p.z + 0.0030);
	if (s < 0.5) { return 0.0; }
	if (s > 1.5) { return open_sky; }
	s += step(textureLod(shade_map, p.xy + turn * DISC[1], 0.0).r, p.z + 0.0030) + step(textureLod(shade_map, p.xy + turn * DISC[3], 0.0).r, p.z + 0.0030);
	s += step(textureLod(shade_map, p.xy + turn * DISC[5], 0.0).r, p.z + 0.0030) + step(textureLod(shade_map, p.xy + turn * DISC[9], 0.0).r, p.z + 0.0030);
	return s / 6.0 * open_sky;
}

// the bright edge from the masts behind him: only where the figure turns away from the camera, more on the upper side
vec3 edge_light(vec3 n, vec3 v) { return show * smoothstep(0.42, 0.95, 1.0 - max(dot(n, v), 0.0)) * (0.35 + 0.65 * clamp(n.y + 0.45, 0.0, 1.0)) * vec3(0.86, 1.00, 1.28); }
vec3 sky_light(vec3 n) { return mix(DOWN, UP, n.y * 0.5 + 0.5); }

// the picture of the stadium in the direction d
vec3 glint(vec3 d, float blur) { return textureLod(around, vec2(atan(d.x, -d.z) * 0.15915494 + 0.5, acos(clamp(d.y, -1.0, 1.0)) * 0.31830989), blur).rgb; }

// from light to screen. Colours stay what they are (a club's red stays its red); only what is brighter than the screen can show is rolled off
vec3 film(vec3 c) {
	c *= exposure;
	float x = min(c.r, min(c.g, c.b));
	c -= x < 0.08 ? x - 6.25 * x * x : 0.04;
	float peak = max(c.r, max(c.g, c.b));
	if (peak > 0.70) {
		float top = 1.0 - 0.09 / (peak - 0.40);
		c *= top / peak;
		c = mix(vec3(top), c, 1.0 / (0.22 * (peak - top) + 1.0));
	}
	return c;
}

vec3 far_away(vec3 c, float metres) { return mix(c, haze.rgb, smoothstep(haze_span.x, haze_span.y, metres)); }

// true while the picture for the shadows is taken
#define FOR_SHADOW (CAMERA_VISIBLE_LAYERS == 2u)
#define NEARNESS(at) vec3((shade_from * vec4(at, 1.0)).z)

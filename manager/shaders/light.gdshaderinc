// The light of a night match, worked out in one go for every material: four masts of floodlights and the glow of the stands.
// The engine's own lamps with shadows add their light wrongly in this renderer (after the picture is already made for the screen), so we do it ourselves.
global uniform sampler2D shade_map : filter_nearest, repeat_disable; // seen from the brightest mast: how near to it is the first thing it meets
global uniform mat4 shade_from; // from a place in the stadium to that picture (x, y = where, z = how near, 0 to 1)
global uniform sampler2D around : filter_linear_mipmap, repeat_enable; // the stadium all around, for glints
global uniform float exposure;
global uniform vec4 haze; // colour of the night air
global uniform vec2 haze_span; // metres from the camera: from where it begins to where nothing else is seen

const vec3 M1 = vec3(-0.3540, 0.8142, 0.4602);
const vec3 M2 = vec3(0.5168, 0.7657, 0.3828);
const vec3 M3 = vec3(-0.4724, 0.7558, -0.4535);
const vec3 M4 = vec3(0.4068, 0.7396, -0.5362);
const vec3 C1 = vec3(1.08, 1.032, 0.941);
const vec3 C2 = vec3(0.450, 0.450, 0.450);
const vec3 C3 = vec3(0.347, 0.396, 0.500);
const vec3 C4 = vec3(0.350, 0.385, 0.460);
const vec3 UP = vec3(0.400, 0.430, 0.490);
const vec3 DOWN = vec3(0.075, 0.100, 0.060);

const vec2 DISC[12] = {vec2(-0.326, -0.406), vec2(-0.840, -0.074), vec2(-0.696, 0.457), vec2(-0.203, 0.621), vec2(0.962, -0.195), vec2(0.473, -0.480), vec2(0.519, 0.767), vec2(0.185, -0.893), vec2(0.507, 0.064), vec2(0.896, 0.412), vec2(-0.322, -0.933), vec2(-0.792, -0.598)};

// how much of the brightest mast reaches this place: 1 all, 0 none. soft = metres
float sun_at(vec3 at, vec3 n, float soft, vec2 pixel) {
	vec3 p = (shade_from * vec4(at + n * 0.014, 1.0)).xyz;
	if (min(p.x, p.y) < 0.0 || max(p.x, p.y) > 1.0) { return 1.0; }
	float a = fract(52.9829189 * fract(dot(pixel, vec2(0.06711056, 0.00583715)))) * 6.2832;
	mat2 turn = mat2(vec2(cos(a), sin(a)), vec2(-sin(a), cos(a))) * (soft * length(shade_from[0].xyz + vec3(0.0)));
	float s = 0.0;
	for (int i = 0; i < 12; i++) { s += step(textureLod(shade_map, p.xy + turn * DISC[i], 0.0).r, p.z + 0.0030); }
	return s / 12.0;
}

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

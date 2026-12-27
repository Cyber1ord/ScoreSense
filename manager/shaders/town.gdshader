shader_type spatial;
// Everything in the club town: one material, so that it is drawn in a few strokes.
// COLOR.rgb the colour, UV in metres along the wall, UV2.x what it is made of
render_mode cull_disabled, specular_disabled;
uniform float evening = 0.0;
uniform vec3 seat1 = vec3(.8, .1, .1);
uniform vec3 seat2 = vec3(.9);
varying flat float kind;
varying vec3 place;

float grain(vec2 p) { return fract(sin(dot(floor(p), vec2(12.9898, 78.233))) * 43758.5453); }
float soft(vec2 p) {
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(grain(p), grain(p + vec2(1, 0)), f.x), mix(grain(p + vec2(0, 1)), grain(p + vec2(1, 1)), f.x), f.y);
}
// a stripe with edges as soft as one dot of the screen
float band(float x, float from, float to) {
	float w = max(fwidth(x), .0001);
	return smoothstep(from - w, from + w, x) - smoothstep(to - w, to + w, x);
}

void vertex() {
	kind = UV2.x;
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 c = COLOR.rgb;
	float rough = .95;
	vec3 glow = vec3(0.0);
	float k = floor(kind + .5);
	if (k == 1.0) {                                   // windows: every 3.4 m, every floor of 3.6 m
		vec2 q = vec2(UV.x / 3.4, UV.y / 3.6);
		vec2 f = fract(q);
		float far = smoothstep(.55, .16, max(fwidth(q.x), fwidth(q.y)));
		float w = band(f.x, .18, .82) * band(f.y, .30, .80);
		float bar = band(f.x, .485, .515);
		float r = grain(q + 7.0);
		vec3 glass = mix(vec3(.10, .17, .25), vec3(.30, .42, .53), f.y * .6 + r * .3);
		c = mix(c, glass, mix(.32, w * (1.0 - bar * .7), far));
		glow = vec3(1.0, .78, .42) * w * step(.45, r) * evening * .9;
	} else if (k == 2.0) {                            // glass from the ground to the roof
		vec2 q = vec2(UV.x / 2.4, UV.y / 3.6);
		vec2 f = fract(q);
		float bar = 1.0 - band(f.x, .05, .95) * band(f.y, .07, .95);
		vec3 glass = mix(vec3(.12, .25, .36), vec3(.42, .58, .69), clamp(UV.y / 18.0 + grain(q) * .25, 0.0, 1.0));
		c = mix(glass, c, bar * smoothstep(.7, .2, fwidth(q.x)));
		glow = vec3(1.0, .82, .5) * (1.0 - bar) * step(.35, grain(q + 3.0)) * evening * .7;
	} else if (k == 3.0) {                            // a pitch, mown in stripes; UV from 0 to 1, UV2.y how many stripes
		float s = step(.5, fract(UV.x * UV2.y));
		c *= mix(.90, 1.08, s) * (.94 + .12 * soft(place.xz * .6));
	} else if (k == 4.0) {                            // grass of the town
		float n = soft(place.xz * .035) * .6 + soft(place.xz * .21) * .4;
		c = mix(c * .84, c * 1.14, n);
	} else if (k == 5.0) {                            // seats: UV.x along the stand, UV.y rows
		float row = fract(UV.y);
		float near = smoothstep(.7, .2, fwidth(UV.y));
		float way = band(fract(UV.x / 11.0), .0, .09);
		float who = step(.5, fract(UV.x / 66.0 + UV2.y));
		c = mix(seat1, seat2, who * .9);
		c *= mix(.86, mix(.62, 1.05, smoothstep(.1, .5, row)), near);
		c = mix(c, vec3(.60, .62, .64), way * .8);
	} else if (k == 6.0) {                            // a road, UV.x across from -1 to 1, UV.y along
		float mid = band(abs(UV.x), -.02, .022) * band(fract(UV.y / 7.0), .1, .6);
		float side = band(abs(UV.x), .86, .91);
		c *= .92 + .14 * soft(place.xz * .5);
		c = mix(c, vec3(.88), max(mid, side * .6));
	} else if (k == 7.0) {                            // the bays of a car park
		c = mix(c, vec3(.85), band(fract(UV.x / 2.7), .0, .05) * band(fract(UV.y / 16.0), .0, .32) * .9);
		c = mix(c, vec3(.85), band(fract(UV.x / 2.7), .0, .05) * band(fract(UV.y / 16.0), .68, 1.0) * .9);
	} else if (k == 8.0) {                            // sheets of a roof
		c *= mix(1.0, .90, band(fract(UV.x / 1.6), .0, .16) * smoothstep(.6, .15, fwidth(UV.x / 1.6)));
	} else if (k == 9.0) {                            // leaves
		c *= .80 + .34 * soft(place.xz * 1.3 + place.y);
	} else if (k == 10.0) {                           // a lamp
		glow = c * (.25 + evening * 2.0);
	}
	ALBEDO = pow(max(c, vec3(0.0)), vec3(2.2));            // the colours above are written as the eye sees them
	EMISSION = glow;
	ROUGHNESS = rough;
	if (dot(NORMAL, VIEW) < 0.0) {                    // a thin wall is lit on the side that is looked at
		NORMAL = -NORMAL;
	}
}

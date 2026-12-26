shader_type sky;
global uniform float exposure;
global uniform vec3 sky_low; // black at night
global uniform vec3 sky_high;
global uniform vec4 weather;
global uniform vec4 haze;
uniform sampler2D clouds : filter_linear_mipmap, repeat_enable;
void sky() {
	vec3 c = mix(vec3(0.085, 0.135, 0.22), vec3(0.012, 0.020, 0.045), pow(clamp(EYEDIR.y, 0.0, 1.0), 0.55)) * exposure;
	c = mix(c, haze.rgb * exposure, weather.w * 0.8);
	COLOR = pow(c, vec3(1.0 / 2.2)); // here the engine expects the colour as the screen shows it
	if (sky_high.b > 0.01) {
		float h = clamp(EYEDIR.y, 0.02, 1.0);
		vec2 at = EYEDIR.xz / (h + 0.18);
		float w = texture(clouds, at * 0.09).r * 0.6 + texture(clouds, at * 0.23 + 0.3).g * 0.4;
		vec3 blue = mix(sky_low, sky_high, pow(h, 0.55));
		COLOR = mix(blue, mix(vec3(1.0), sky_low, 0.25), smoothstep(0.50, 0.78, w) * 0.75 * smoothstep(0.0, 0.25, h));
		COLOR = mix(COLOR, mix(sky_low, sky_high, h) * (0.86 + 0.28 * w), weather.w); // no blue left
	}
}

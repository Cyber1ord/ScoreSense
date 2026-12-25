shader_type sky;
global uniform float exposure;
void sky() {
	vec3 c = mix(vec3(0.085, 0.135, 0.22), vec3(0.012, 0.020, 0.045), pow(clamp(EYEDIR.y, 0.0, 1.0), 0.55)) * exposure;
	COLOR = pow(c, vec3(1.0 / 2.2)); // here the engine expects the colour as the screen shows it
}

// The stadium behind the men, as a camera sees it that is sharp on them
shader_type sky;
uniform sampler2D around_pic : filter_linear_mipmap, repeat_enable;
uniform float blur = 2.0;
void sky() {
	vec3 c = vec3(0.0);
	float s = exp2(blur) / 4096.0;
	for (int i = 0; i < 16; i++) {
		float a = float(i) * 2.39996, r = sqrt((float(i) + 0.5) / 16.0) * 2.2;
		c += textureLod(around_pic, SKY_COORDS + vec2(cos(a), 2.0 * sin(a)) * r * s, blur).rgb;
	}
	c /= 16.0;
	COLOR = c; // here the engine expects the colour as the screen shows it
}

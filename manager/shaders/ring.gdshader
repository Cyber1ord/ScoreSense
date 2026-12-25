// Seats, walls, roof, light boards, screens: flat pieces with their light already in them
shader_type spatial;
render_mode unshaded, cull_back;
#include "light.gdshaderinc"
uniform sampler2D pic : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform float has_pic = 1.0;
uniform vec3 tint : source_color = vec3(1.0); // seats in the colour of the club
uniform float tinted = 0.0;
uniform vec2 slide = vec2(0.0);
uniform float hazy = 1.0;
uniform float own_light = 0.0; // 1: it shines by itself, the sun changes nothing
varying vec3 tone;
varying vec3 place;
void vertex() {
	tone = COLOR.rgb * COLOR.rgb * 4.8;
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
	vec4 t = texture(pic, UV + slide);
	if (t.a < 0.5) { discard; }
	vec3 c = tone * mix(vec3(1.0), t.rgb, has_pic);
	// where the picture is a pure grey between two marks it is a seat and takes the colour
	c *= mix(vec3(1.0), tint, tinted * step(0.30, t.g));
	if (roof.w > 0.5) { c = mix(c * mix(vec3(1.5, 1.6, 1.8), vec3(4.6, 4.4, 4.0), roof_at(place)), c, own_light); }
	ALBEDO = film(mix(c, far_away(c, -VERTEX.z), hazy));
}

shader_type spatial;
render_mode unshaded;
#include "light.gdshaderinc"
uniform sampler2D pic : source_color, repeat_enable, filter_linear_mipmap;
global uniform vec4 weather;
varying vec3 at;
void vertex() { at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	if (FOR_SHADOW) {
		ALBEDO = NEARNESS(at);
	} else {
		vec3 n = mat3(INV_VIEW_MATRIX) * normalize(NORMAL), v = mat3(INV_VIEW_MATRIX) * VIEW, h = normalize(v + M1);
		float sun = sun_at(at, n, 0.01, FRAGCOORD.xy), low = 0.55 + 0.45 * smoothstep(-0.9, 0.6, n.y);
		vec4 nl = clamp(vec4(dot(n, M1), dot(n, M2), dot(n, M3), dot(n, M4)), 0.0, 1.0);
		vec3 skin = texture(pic, UV).rgb;
		if (weather.y > 0.5) { skin *= vec3(1.0, 0.36, 0.06); } // orange in the snow
		ALBEDO = film(skin * 0.9 * (C1 * nl.x * sun + C2 * nl.y + C3 * nl.z + C4 * nl.w + sky_light(n)) * low + C1 * sun * pow(max(dot(n, h), 0.0), 40.0) * 0.12);
	}
}

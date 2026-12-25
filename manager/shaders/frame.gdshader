// Goal posts and flag poles: white, a little shiny
shader_type spatial;
render_mode unshaded;
#include "light.gdshaderinc"
uniform vec3 paint : source_color = vec3(1.0);
varying vec3 at;
void vertex() { at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	if (FOR_SHADOW) {
		ALBEDO = NEARNESS(at);
	} else {
		vec3 n = mat3(INV_VIEW_MATRIX) * normalize(NORMAL) * (FRONT_FACING ? 1.0 : -1.0), v = mat3(INV_VIEW_MATRIX) * VIEW, h = normalize(v + M1);
		vec4 nl = clamp(vec4(dot(n, M1), dot(n, M2), dot(n, M3), dot(n, M4)), 0.0, 1.0);
		ALBEDO = film(COLOR.r * paint * (C1 * nl.x + C2 * nl.y + C3 * nl.z + C4 * nl.w + sky_light(n)) + C1 * pow(max(dot(n, h), 0.0), 40.0) * 0.2 * COLOR.r);
	}
}

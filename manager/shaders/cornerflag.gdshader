shader_type spatial;
render_mode unshaded, cull_disabled;
#include "light.gdshaderinc"
uniform vec3 paint : source_color = vec3(1.0);
global uniform float now;
varying float fold;
void vertex() {
	float x = VERTEX.x, a = x * 11.0 - now * 7.0 + NODE_POSITION_WORLD.z;
	VERTEX.z += sin(a) * x * 0.22;
	fold = cos(a) * min(1.0, x * 4.0);
}
void fragment() { ALBEDO = film(paint * (1.15 + 0.35 * fold)); }

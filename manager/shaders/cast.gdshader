// A whole man who is only there for his shadow. A little slimmer than he is, so that it does not fall on his own shirt
shader_type spatial;
render_mode unshaded;
#include "light.gdshaderinc"
#include "crew.gdshaderinc"
varying vec3 at;
void vertex() {
	VERTEX = lean(row_of(INSTANCE_CUSTOM.x), VERTEX, NORMAL, CAMERA_POSITION_WORLD, 0.013);
	bend(row_of(INSTANCE_CUSTOM.x), CUSTOM0, VERTEX, NORMAL, TANGENT, BINORMAL);
	at = VERTEX;
}
void fragment() { ALBEDO = NEARNESS(at); }

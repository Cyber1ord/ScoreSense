// A head that is only there for its shadow
shader_type spatial;
render_mode unshaded;
#include "light.gdshaderinc"
#include "crew.gdshaderinc"
varying vec3 at;
void vertex() {
	VERTEX = lean(row_of(INSTANCE_CUSTOM.x), VERTEX, NORMAL, CAMERA_POSITION_WORLD, 0.0);
	bend(row_of(INSTANCE_CUSTOM.x), CUSTOM0, VERTEX, NORMAL, TANGENT, BINORMAL);
	at = VERTEX;
}
void fragment() { ALBEDO = NEARNESS(at); }

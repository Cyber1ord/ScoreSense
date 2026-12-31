// Locks of hair on small cards, drawn from both sides
shader_type spatial;
render_mode unshaded, cull_disabled;
#include "light.gdshaderinc"
#include "crew.gdshaderinc"
uniform sampler2D colour : source_color, filter_linear_mipmap, repeat_disable;
varying float open;
varying vec3 at;
varying flat vec3 dye;
void vertex() {
	int row = row_of(INSTANCE_CUSTOM.x);
	open = COLOR.r;
	dye = texelFetch(wear, ivec2(2, row), 0).rgb * 0.74;
	hairdo(row, 1.0, VERTEX);
	mould(row, VERTEX);
	VERTEX = lean(row, VERTEX, NORMAL, CAMERA_POSITION_WORLD, 0.0);
	bend(row, CUSTOM0, VERTEX, NORMAL, TANGENT, BINORMAL);
	at = VERTEX;
}
void fragment() {
	vec4 c = texture(colour, UV);
	if (c.a < 0.42) { discard; }
	if (FOR_SHADOW) {
		ALBEDO = NEARNESS(at);
	} else {
		mat3 out_of_view = mat3(INV_VIEW_MATRIX);
		vec3 n = out_of_view * normalize(NORMAL) * (FRONT_FACING ? 1.0 : -1.0); // the engine turns the light round on the back of a lock: turn it back, both sides are lit alike
		float sun = sun_at(at, n, 0.014, FRAGCOORD.xy), deep = 0.45 + 0.55 * open;
		vec4 nl = clamp((vec4(dot(n, M1), dot(n, M2), dot(n, M3), dot(n, M4)) + 0.35) / 1.35, 0.0, 1.0);
		vec3 light = C1 * nl.x * sun + (C2 * nl.y + C3 * nl.z + C4 * nl.w) * deep + sky_light(n) * deep;
		ALBEDO = film(c.rgb * dye * light * deep);
	}
}

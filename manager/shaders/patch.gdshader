// Soft dark patches on the grass: one under each man and the ball, and long faint ones for the other three masts
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never;
void fragment() {
	float r = length(UV * 2.0 - 1.0);
	ALBEDO = vec3(0.0);
	ALPHA = COLOR.a * (r < 0.5 ? mix(1.0, 0.52, r * 2.0) : mix(0.52, 0.0, min(1.0, r * 2.0 - 1.0)));
}

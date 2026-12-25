// The stadium behind the menus in the colours of his club: how much of the first colour belongs where is in the upper half of the plan, of the second in the lower one.
shader_type canvas_item;
uniform sampler2D plan : filter_linear, repeat_disable;
uniform vec3 first;
uniform vec3 second;
void fragment() {
	vec2 at = vec2(UV.x, clamp(UV.y, 0.0013, 0.9987) * 0.5);
	COLOR.rgb = texture(TEXTURE, UV).rgb + texture(plan, at).r * first + texture(plan, at + vec2(0.0, 0.5)).r * second;
}

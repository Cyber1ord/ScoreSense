shader_type spatial;
render_mode unshaded;
#include "light.gdshaderinc"
#include "crew.gdshaderinc"
varying float open;
varying vec3 at;
varying flat vec3 boot;
varying vec3 own; // along the foot from the ankle, across it, and how high: metres
float dot_(vec2 p) { return fract(sin(dot(floor(p), vec2(12.9898, 78.233))) * 43758.5453); }
void vertex() {
	int row = row_of(INSTANCE_CUSTOM.x);
	open = COLOR.r;
	boot = texelFetch(wear, ivec2(1, row), 0).rgb;
	own = vec3(UV2, VERTEX.y);
	VERTEX = lean(row, VERTEX, NORMAL, CAMERA_POSITION_WORLD, 0.007);
	bend(row, CUSTOM0, VERTEX, NORMAL, TANGENT, BINORMAL);
	at = VERTEX;
}
void fragment() {
	if (FOR_SHADOW) {
		ALBEDO = NEARNESS(at);
	} else {
		// a boot of our own: a knitted collar, laces over the instep, a plate under the foot, and a heel in a second shade
		float along = own.x, high = own.z, soft = max(fwidth(high), 0.0004), sl = max(fwidth(along), 0.0004), tw = max(fwidth(own.y), 0.0004);
		float mid_ = own.y - (0.006 - 0.05 * max(along - 0.08, 0.0)), up = (mat3(INV_VIEW_MATRIX) * normalize(NORMAL)).y;
		vec2 s = vec2(0.0);
		float lightness = dot(boot, vec3(0.3, 0.59, 0.11));
		vec3 second = lightness > 0.45 ? boot * 0.30 : lightness < 0.05 ? vec3(0.42) : mix(boot * 0.42, vec3(0.02), 0.25);
		float sweep = along - (0.020 + 1.10 * (high - 0.045)) ;
		vec3 a = mix(second, boot, smoothstep(-0.010, 0.030, sweep));
		float line = abs(sweep - 0.040) - 0.0022; // one bright line where the two shades meet
		a = mix(a, lightness > 0.45 ? vec3(0.05) : vec3(0.78), clamp(0.5 - line / sl, 0.0, 1.0) * step(0.016, high) * step(high, 0.070) * step(0.012, abs(mid_)));
		float throat = (1.0 - smoothstep(0.013, 0.016, abs(mid_))) * smoothstep(0.028, 0.034, along) * (1.0 - smoothstep(0.094, 0.100, along)) * smoothstep(0.040, 0.050, high);
		a = mix(a, second * 0.8, throat);
		float wave = fract((along - abs(mid_) * 0.35) / 0.0105) - 0.5, lace = throat * (1.0 - smoothstep(0.20, 0.30 + sl * 40.0, abs(wave)));
		a = mix(a, lightness > 0.45 ? vec3(0.70) : vec3(0.80), lace);
		s.x += lace * wave * 1.6;
		float collar = smoothstep(0.066, 0.070, high) * step(along, 0.045);
		a = mix(a, second * (0.75 + 0.25 * step(0.5, fract(along * 480.0))), collar);
		float plate = 1.0 - smoothstep(0.0125 - soft, 0.0125 + soft, high - 0.004 * smoothstep(0.0, -0.05, along));
		a = mix(a, lightness < 0.05 ? vec3(0.55) : vec3(0.030), plate);
		float knit = clamp(1.4 - sl * 900.0, 0.0, 1.0) * (1.0 - max(max(lace, plate), collar));
		a *= 1.0 - 0.14 * knit * step(0.55, dot_(vec2(along, own.y + high) * 620.0));
		vec3 r = vec3(0.0, 0.0, 0.45 * (1.0 - max(max(lace, collar), throat)));
		mat3 out_of_view = mat3(INV_VIEW_MATRIX);
		vec3 n = out_of_view * normalize(NORMAL + TANGENT * s.x + BINORMAL * s.y), v = out_of_view * VIEW;
		a *= 0.80;
		float sun = sun_at(at, out_of_view * NORMAL, 0.014, FRAGCOORD.xy);
		vec4 nl = clamp(vec4(dot(n, M1), dot(n, M2), dot(n, M3), dot(n, M4)), 0.0, 1.0);
		vec3 col = a * (C1 * nl.x * sun + (C2 * nl.y + C3 * nl.z + C4 * nl.w) * open + sky_light(n) * open);
		float f = 0.04 + 0.5 * pow(1.0 - max(dot(n, v), 0.0), 5.0);
		vec3 h = normalize(v + M1);
		col += C1 * sun * pow(max(dot(n, h), 0.0), 60.0) * 0.35 * (0.4 + r.b) + glint(reflect(-v, n), 4.0) * f * open + edge_light(n, v) * (0.10 + 0.6 * a);
		ALBEDO = film(col);
	}
}

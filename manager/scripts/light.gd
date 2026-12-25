class_name Light
## The light on the pitch. Every shader reads it (shaders/light.gdshaderinc).
static var now := ""

## from where, how strong: four lamps, then the sky, the grass, the haze and where it begins, the sky low and high
const KINDS := {
	"studio": [[Vector3(-0.44, 0.58, 0.69), Vector3(0.70, 0.12, 0.70), Vector3(-0.64, 0.22, -0.74), Vector3(0.68, 0.30, -0.67)],
		[Vector3(1.04, 0.995, 0.93), Vector3(0.345, 0.355, 0.385), Vector3(0.66, 0.74, 0.90), Vector3(1.00, 1.04, 1.14)],
		Vector3(0.325, 0.348, 0.392), Vector3(0.105, 0.112, 0.132), Vector4(0.0065, 0.0159, 0.0395, 1), 0.0, Vector3.ZERO, Vector3.ZERO, 1.0],
	"night": [[Vector3(-0.3540, 0.8142, 0.4602), Vector3(0.5168, 0.7657, 0.3828), Vector3(-0.4724, 0.7558, -0.4535), Vector3(0.4068, 0.7396, -0.5362)],
		[Vector3(1.08, 1.032, 0.941), Vector3(0.450, 0.450, 0.450), Vector3(0.347, 0.396, 0.500), Vector3(0.350, 0.385, 0.460)],
		Vector3(0.400, 0.430, 0.490), Vector3(0.075, 0.100, 0.060), Vector4(0.0065, 0.0159, 0.0395, 1), 0.0, Vector3.ZERO, Vector3.ZERO, 1.0],
	"day": [[Vector3(0.4497, 0.6795, 0.5796), Vector3(-0.62, 0.62, 0.48), Vector3(-0.55, 0.55, -0.62), Vector3(0.50, 0.60, -0.62)],
		[Vector3(2.42, 2.28, 1.98), Vector3(0.24, 0.26, 0.30), Vector3(0.17, 0.19, 0.24), Vector3(0.17, 0.19, 0.24)],
		Vector3(0.80, 0.90, 1.08), Vector3(0.22, 0.29, 0.14), Vector4(0.20, 0.27, 0.36, 1), 1.0, Vector3(0.72, 0.82, 0.92), Vector3(0.20, 0.42, 0.74), 1.0],
}


static func set_(kind: String) -> void:
	if now == kind:
		return
	now = kind
	var k: Array = KINDS[kind]
	for i in 4:
		var d: Vector3 = (k[0][i] as Vector3).normalized()
		RenderingServer.global_shader_parameter_set("lamp%d" % (i + 1), d)
		RenderingServer.global_shader_parameter_set("face%d" % (i + 1), Vector3(d.x, 0, d.z).normalized() * .848 + Vector3(0, .53, 0))
		RenderingServer.global_shader_parameter_set("shine%d" % (i + 1), k[1][i])
	RenderingServer.global_shader_parameter_set("above", k[2])
	RenderingServer.global_shader_parameter_set("below", k[3])
	RenderingServer.global_shader_parameter_set("haze", k[4])
	RenderingServer.global_shader_parameter_set("roof", Vector4(64.7, 45.9, 30.5, k[5]))
	RenderingServer.global_shader_parameter_set("sky_low", k[6])
	RenderingServer.global_shader_parameter_set("sky_high", k[7])
	Shade.light = (k[0][0] as Vector3).normalized()


## the sun is up until the late afternoon
static func at(hour: String) -> String:
	return "day" if hour < "16:30" else "night"

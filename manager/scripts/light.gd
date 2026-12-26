class_name Light
## The light on the pitch. Every shader reads it (shaders/light.gdshaderinc).
static var now := ""

## from where, how strong: four lamps, then the sky, the grass, the haze and where it begins, the sky low and high
const KINDS := {
	"studio": [[Vector3(-0.50, 0.60, 0.62), Vector3(0.70, 0.12, 0.70), Vector3(-0.64, 0.22, -0.74), Vector3(0.68, 0.30, -0.67)],
		[Vector3(1.12, 1.07, 1.00), Vector3(0.300, 0.310, 0.340), Vector3(0.66, 0.74, 0.90), Vector3(1.00, 1.04, 1.14)],
		Vector3(0.300, 0.322, 0.365), Vector3(0.100, 0.106, 0.126), Vector4(0.0065, 0.0159, 0.0395, 1), 0.0, Vector3.ZERO, Vector3.ZERO, 1.0],
	"night": [[Vector3(-0.3540, 0.8142, 0.4602), Vector3(0.5168, 0.7657, 0.3828), Vector3(-0.4724, 0.7558, -0.4535), Vector3(0.4068, 0.7396, -0.5362)],
		[Vector3(1.24, 1.19, 1.09), Vector3(0.520, 0.520, 0.520), Vector3(0.390, 0.445, 0.560), Vector3(0.395, 0.435, 0.520)],
		Vector3(0.460, 0.490, 0.550), Vector3(0.075, 0.100, 0.060), Vector4(0.0065, 0.0159, 0.0395, 1), 0.0, Vector3.ZERO, Vector3.ZERO, 1.0],
	"day": [[Vector3(0.4497, 0.6795, 0.5796), Vector3(-0.62, 0.62, 0.48), Vector3(-0.55, 0.55, -0.62), Vector3(0.50, 0.60, -0.62)],
		[Vector3(2.42, 2.28, 1.98), Vector3(0.24, 0.26, 0.30), Vector3(0.17, 0.19, 0.24), Vector3(0.17, 0.19, 0.24)],
		Vector3(0.80, 0.90, 1.08), Vector3(0.22, 0.29, 0.14), Vector4(0.20, 0.27, 0.36, 1), 1.0, Vector3(0.72, 0.82, 0.92), Vector3(0.20, 0.42, 0.74), 1.0],
	"grey": [[Vector3(0.32, 0.86, 0.40), Vector3(-0.62, 0.62, 0.48), Vector3(-0.55, 0.55, -0.62), Vector3(0.50, 0.60, -0.62)],
		[Vector3(0.62, 0.64, 0.68), Vector3(0.30, 0.31, 0.34), Vector3(0.26, 0.28, 0.31), Vector3(0.26, 0.28, 0.31)],
		Vector3(1.02, 1.08, 1.18), Vector3(0.26, 0.31, 0.20), Vector4(0.26, 0.30, 0.34, 1), 1.0, Vector3(0.66, 0.70, 0.74), Vector3(0.48, 0.53, 0.59), 1.0],
	"dusk": [[Vector3(0.52, 0.62, 0.58), Vector3(-0.50, 0.70, 0.48), Vector3(-0.47, 0.76, -0.45), Vector3(0.41, 0.74, -0.54)],
		[Vector3(1.70, 1.12, 0.66), Vector3(0.44, 0.42, 0.44), Vector3(0.36, 0.37, 0.46), Vector3(0.36, 0.37, 0.46)],
		Vector3(0.78, 0.74, 0.86), Vector3(0.24, 0.22, 0.13), Vector4(0.30, 0.20, 0.17, 1), 1.0, Vector3(0.96, 0.66, 0.42), Vector3(0.26, 0.32, 0.56), 1.0],
}


## what the weather makes of it: [how wet, how much snow lies, does it snow, how grey the sky is], and from where to where the haze goes
const SKY := {"sun": [0, 0, 0, 0], "heat": [0, 0, 0, 0], "clouds": [0, 0, 0, .8], "rain": [1, 0, 0, 1], "snow": [.2, .9, 1, 1], "fog": [.35, 0, 0, 1]}
const SPAN := {"rain": Vector2(35, 235), "snow": Vector2(24, 200), "fog": Vector2(6, 128)}
static var span := Vector2(45, 290)


## kind: studio, night, day, grey, dusk. sky: a word of Weather
static func set_(kind: String, sky := "sun") -> void:
	if kind == "day" and sky in ["clouds", "rain", "snow", "fog"]:
		kind = "grey"
	if now == kind + sky:
		return
	now = kind + sky
	sunny = kind in ["day", "grey", "dusk"]
	span = SPAN.get(sky, Vector2(45, 290)) if kind != "studio" else Vector2(45, 290)
	var w: Array = SKY[sky if kind != "studio" else "sun"]
	RenderingServer.global_shader_parameter_set("weather", Vector4(w[0], w[1], w[2], w[3]))
	var k: Array = KINDS[kind]
	for i in 4:
		var d: Vector3 = (k[0][i] as Vector3).normalized()
		RenderingServer.global_shader_parameter_set("lamp%d" % (i + 1), d)
		RenderingServer.global_shader_parameter_set("face%d" % (i + 1), Vector3(d.x, 0, d.z).normalized() * .848 + Vector3(0, .53, 0))
		RenderingServer.global_shader_parameter_set("shine%d" % (i + 1), k[1][i])
	RenderingServer.global_shader_parameter_set("above", k[2])
	RenderingServer.global_shader_parameter_set("below", k[3])
	var air: Vector4 = k[4]
	if sky in ["rain", "snow", "fog"] and kind != "studio":
		air = {"rain": Vector4(.20, .23, .27, 1), "snow": Vector4(.46, .50, .56, 1), "fog": Vector4(.50, .54, .58, 1)}[sky] if kind != "night" else {"rain": Vector4(.034, .046, .066, 1), "snow": Vector4(.050, .064, .092, 1), "fog": Vector4(.105, .125, .155, 1)}[sky]
	RenderingServer.global_shader_parameter_set("haze", air)
	RenderingServer.global_shader_parameter_set("roof", Vector4(64.7, 45.9, 30.5, k[5]))
	RenderingServer.global_shader_parameter_set("sky_low", k[6])
	RenderingServer.global_shader_parameter_set("sky_high", k[7])
	Shade.light = (k[0][0] as Vector3).normalized()


static var sunny := false


## the sun is up until the late afternoon, in summer it goes down during an evening match
static func at(hour: String, month := 1, below := false) -> String:
	var summer: bool = month in ([10, 11, 12, 1, 2, 3] if below else [4, 5, 6, 7, 8, 9])
	return "day" if hour < ("18:00" if summer else "16:00") else "dusk" if summer and hour < "19:30" or not summer and hour < "17:00" else "night"

shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;

// R = normalized shore distance, G = normalized arc length,
// B = outward-normal angle, A = island interior mask.
uniform sampler2D shoreline_field : repeat_disable, filter_linear;
uniform sampler2D breakup_texture : repeat_enable, filter_linear_mipmap;
uniform sampler2D page_texture : repeat_disable, filter_nearest;

uniform float wave_time = 0.0;
uniform float field_extent = 8.0;
uniform float maximum_field_distance = 3.2;

uniform float wave_density = 1.55;
uniform float wave_speed = 0.78;
uniform float wave_alpha : hint_range(0.0, 0.6) = 0.40;
uniform float foam_alpha : hint_range(0.0, 0.8) = 0.66;
uniform vec2 incoming_shore_direction = vec2(0.28, 0.96);

uniform vec4 wave_color : source_color = vec4(0.435, 0.529, 0.573, 1.0);
uniform vec4 foam_color : source_color = vec4(0.643, 0.682, 0.659, 1.0);
uniform vec4 foam_ink_color : source_color = vec4(0.149, 0.235, 0.271, 1.0);

varying vec2 local_water_position;

const float TAU_VALUE = 6.28318530718;


float anti_aliased_band(float value, float center, float half_width) {
	float delta = abs(value - center);
	float antialias = max(fwidth(value) * 1.35, 0.006);
	return 1.0 - smoothstep(half_width, half_width + antialias, delta);
}


void vertex() {
	local_water_position = VERTEX.xz;
}


void fragment() {
	vec2 field_uv = local_water_position / (field_extent * 2.0) + 0.5;
	if (
		field_uv.x <= 0.0
		|| field_uv.x >= 1.0
		|| field_uv.y <= 0.0
		|| field_uv.y >= 1.0
	) {
		discard;
	}

	vec4 shore = texture(shoreline_field, field_uv);
	float distance_to_shore = shore.r * maximum_field_distance;
	float along_shore = shore.g;
	float outside_island = 1.0 - smoothstep(0.42, 0.58, shore.a);

	float normal_angle = shore.b * TAU_VALUE - 3.14159265359;
	vec2 outward_normal = vec2(cos(normal_angle), sin(normal_angle));
	// Keep a directional bias, but never let the far side go calm when the
	// camera orbits around the lighthouse.
	float exposure = 0.52 + 0.48 * smoothstep(
		-0.45,
		0.70,
		dot(outward_normal, normalize(incoming_shore_direction))
	);

	// Three or four broken contour ridges are visible at once.  Increasing
	// time moves phase toward smaller shore distance, so the crests advance
	// toward the island rather than sliding parallel to it.
	float warp = (
		0.085 * sin(along_shore * TAU_VALUE * 5.0 + wave_time * 0.17)
		+ 0.045 * sin(along_shore * TAU_VALUE * 13.0 - wave_time * 0.11)
	);
	float phase = (
		distance_to_shore * wave_density
		+ wave_time * wave_speed
		+ warp
	);
	float ridge_distance = abs(fract(phase) - 0.5);
	float ridge_antialias = max(fwidth(phase) * 1.25, 0.008);
	float crest = 1.0 - smoothstep(
		0.036,
		0.036 + ridge_antialias,
		ridge_distance
	);
	float crest_outer = 1.0 - smoothstep(
		0.072,
		0.072 + ridge_antialias,
		ridge_distance
	);

	float breakup = texture(
		breakup_texture,
		local_water_position * 0.067 + vec2(along_shore * 0.41, 0.17)
	).r;
	float hand_break = (
		0.58 * breakup
		+ 0.26 * (0.5 + 0.5 * sin(along_shore * TAU_VALUE * 23.0 + phase))
		+ 0.16 * (0.5 + 0.5 * sin(along_shore * TAU_VALUE * 47.0 - wave_time * 0.09))
	);
	float broken_ink = smoothstep(0.42, 0.59, hand_break);
	float near_shore_window = (
		smoothstep(0.10, 0.20, distance_to_shore)
		* (1.0 - smoothstep(2.05, 2.45, distance_to_shore))
	);
	float wave = (
		crest
		* broken_ink
		* exposure
		* near_shore_window
		* outside_island
	);
	float wave_ink = (
		max(crest_outer - crest * 0.74, 0.0)
		* broken_ink
		* exposure
		* near_shore_window
		* outside_island
	);

	// Foam is tied to a slower impact pulse.  Arc-length phase offsets keep the
	// whole coastline from flashing at once, while the distance field keeps
	// both the leading foam and its weaker retreat lace parallel to the rocks.
	float impact_signal = (
		0.50
		+ 0.34 * sin(wave_time * 1.85 + along_shore * TAU_VALUE * 4.0)
		+ 0.16 * sin(wave_time * 0.73 - along_shore * TAU_VALUE * 9.0)
	);
	float impact = smoothstep(0.58, 0.88, impact_signal);
	float surge = 0.5 + 0.5 * sin(
		wave_time * 1.85
		+ along_shore * TAU_VALUE * 4.0
		- 0.70
	);
	float foam_center = 0.070 + 0.100 * surge * impact;
	float foam_line = anti_aliased_band(distance_to_shore, foam_center, 0.034);
	float foam_halo = anti_aliased_band(distance_to_shore, foam_center, 0.082);

	float retreat_center = (
		0.200
		+ 0.052 * sin(along_shore * TAU_VALUE * 19.0 - wave_time * 0.86)
	);
	float retreat_lace = anti_aliased_band(
		distance_to_shore,
		retreat_center,
		0.027
	);
	float foam_break = smoothstep(
		0.46,
		0.64,
		0.56 * breakup
		+ 0.27 * (0.5 + 0.5 * sin(along_shore * TAU_VALUE * 31.0 + wave_time * 0.16))
		+ 0.17 * (0.5 + 0.5 * sin(along_shore * TAU_VALUE * 71.0))
	);
	float foam_window = (
		outside_island
		* exposure
		* (1.0 - smoothstep(0.46, 0.62, distance_to_shore))
	);
	float foam = (
		foam_line + retreat_lace * 0.48
	) * foam_break * foam_window * impact;
	float foam_ink = max(foam_halo - foam_line * 0.72, 0.0)
		* foam_break * foam_window * impact;

	float wave_weight = wave * wave_alpha;
	float ink_weight = foam_ink * 0.22 + wave_ink * 0.16;
	float foam_weight = foam * foam_alpha;
	float total_weight = wave_weight + ink_weight + foam_weight;
	if (total_weight < 0.002) {
		discard;
	}

	vec3 color = (
		wave_color.rgb * wave_weight
		+ foam_ink_color.rgb * ink_weight
		+ foam_color.rgb * foam_weight
	) / max(total_weight, 0.0001);

	// This layer renders after the main paper post-process, so it applies the
	// same fixed page grain itself.  The page never moves with wave_time.
	float page_grain = texture(page_texture, SCREEN_UV).r - 0.5;
	color += vec3(page_grain * 0.09);

	ALBEDO = clamp(color, vec3(0.0), vec3(1.0));
	ALPHA = clamp(total_weight, 0.0, 0.68);
}

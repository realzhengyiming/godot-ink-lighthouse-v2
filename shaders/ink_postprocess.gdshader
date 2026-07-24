shader_type spatial;
render_mode unshaded, fog_disabled, depth_draw_never, depth_test_disabled, cull_disabled;

uniform sampler2D screen_texture : hint_screen_texture, repeat_disable, filter_linear;
uniform sampler2D depth_texture : hint_depth_texture, repeat_disable, filter_nearest;
uniform sampler2D normal_texture : hint_normal_roughness_texture, repeat_disable, filter_nearest;
uniform sampler2D paper_texture : repeat_enable, filter_linear_mipmap, hint_default_white;
uniform sampler2D page_texture : repeat_disable, filter_nearest, hint_default_white;
uniform sampler2D hatch_texture : repeat_enable, filter_linear_mipmap, hint_default_white;

// main.gd should set this to 1.0 / viewport_size whenever the window changes.
uniform vec2 pixel_size = vec2(0.001388889, 0.000925926);
uniform float ocean_world_y = -0.68;
uniform float object_mask_start : hint_range(0.0, 0.5) = 0.025;
uniform float object_mask_end : hint_range(0.01, 0.75) = 0.14;

uniform vec4 ink_color : source_color = vec4(0.105, 0.160, 0.185, 1.0);
uniform vec4 inner_ink : source_color = vec4(0.165, 0.220, 0.235, 1.0);
uniform float silhouette_strength : hint_range(0.0, 1.0) = 0.72;
uniform float inner_edge_strength : hint_range(0.0, 1.0) = 0.21;
uniform float depth_threshold : hint_range(0.0001, 0.1) = 0.0030;
uniform float normal_threshold : hint_range(0.01, 1.0) = 0.22;
uniform float outline_radius_px : hint_range(0.5, 2.0) = 0.78;

uniform float hatch_strength : hint_range(0.0, 0.35) = 0.115;
uniform float hatch_frequency : hint_range(0.5, 24.0) = 6.4;
uniform float hatch_line_width : hint_range(0.01, 0.5) = 0.14;
uniform float hatch_dark_luma : hint_range(0.0, 1.0) = 0.30;
uniform float hatch_light_luma : hint_range(0.0, 1.0) = 0.63;
uniform float breakup_scale : hint_range(0.05, 4.0) = 0.32;
uniform float breakup_cutoff : hint_range(0.0, 1.0) = 0.45;

uniform float paper_strength : hint_range(0.0, 1.5) = 0.4;
uniform float paper_texture_pixels : hint_range(128.0, 4096.0) = 1024.0;
uniform vec3 final_tint = vec3(0.995, 0.988, 0.970);

const float PI_VALUE = 3.14159265359;

vec3 reconstruct_view_position(vec2 uv, mat4 inverse_projection) {
	float raw_depth = textureLod(depth_texture, uv, 0.0).r;
	vec3 ndc = vec3(uv * 2.0 - 1.0, raw_depth);
	vec4 view = inverse_projection * vec4(ndc, 1.0);
	return view.xyz / view.w;
}

vec3 decode_view_normal(vec2 uv) {
	return normalize(textureLod(normal_texture, uv, 0.0).xyz * 2.0 - 1.0);
}

float raised_object_mask(vec3 world_position) {
	return smoothstep(
		ocean_world_y + object_mask_start,
		ocean_world_y + object_mask_end,
		world_position.y
	);
}

float anti_aliased_line(vec2 point, vec2 direction, float frequency, float width) {
	float phase = dot(point, normalize(direction)) * frequency * PI_VALUE;
	float wave = abs(sin(phase));
	float antialias = max(fwidth(phase) * 0.42, 0.018);
	return 1.0 - smoothstep(width, width + antialias, wave);
}

vec3 triplanar_weights(vec3 world_normal) {
	vec3 weights = pow(abs(world_normal), vec3(6.0));
	return weights / max(weights.x + weights.y + weights.z, 0.0001);
}

float triplanar_breakup(vec3 world_position, vec3 weights) {
	vec3 p = world_position * breakup_scale;
	float on_x = texture(hatch_texture, p.zy).r;
	float on_y = texture(hatch_texture, p.xz + vec2(0.19, 0.43)).r;
	float on_z = texture(hatch_texture, p.xy + vec2(0.61, 0.11)).r;
	return dot(vec3(on_x, on_y, on_z), weights);
}

float triplanar_hatch(
	vec3 world_position,
	vec3 weights,
	vec2 direction,
	float frequency,
	float width
) {
	float on_x = anti_aliased_line(world_position.zy, direction, frequency, width);
	float on_y = anti_aliased_line(world_position.xz, direction, frequency, width);
	float on_z = anti_aliased_line(world_position.xy, direction, frequency, width);
	return dot(vec3(on_x, on_y, on_z), weights);
}

void vertex() {
	// Godot 4 Forward+ uses reversed Z.  A value of 1.0 places the full-screen
	// quad correctly for the post-process pass.
	POSITION = vec4(VERTEX.xy, 1.0, 1.0);
}

void fragment() {
	vec2 uv = SCREEN_UV;
	vec3 scene = textureLod(screen_texture, uv, 0.0).rgb;
	vec3 center_view = reconstruct_view_position(uv, INV_PROJECTION_MATRIX);
	vec3 center_world = (INV_VIEW_MATRIX * vec4(center_view, 1.0)).xyz;
	vec3 center_view_normal = decode_view_normal(uv);
	vec3 center_world_normal = normalize(mat3(INV_VIEW_MATRIX) * center_view_normal);
	float center_depth = -center_view.z;
	float center_object = raised_object_mask(center_world);

	float silhouette_delta = 0.0;
	float relative_depth_delta = 0.0;
	float normal_delta = 0.0;
	float neighbor_object_max = center_object;

	vec2 offsets[4] = vec2[](
		vec2(1.0, 0.0),
		vec2(-1.0, 0.0),
		vec2(0.0, 1.0),
		vec2(0.0, -1.0)
	);

	for (int i = 0; i < 4; i++) {
		vec2 neighbor_uv = clamp(
			uv + offsets[i] * pixel_size * outline_radius_px,
			vec2(0.0),
			vec2(1.0)
		);
		vec3 neighbor_view = reconstruct_view_position(
			neighbor_uv,
			INV_PROJECTION_MATRIX
		);
		vec3 neighbor_world = (INV_VIEW_MATRIX * vec4(neighbor_view, 1.0)).xyz;
		float neighbor_object = raised_object_mask(neighbor_world);
		neighbor_object_max = max(neighbor_object_max, neighbor_object);
		silhouette_delta = max(silhouette_delta, abs(center_object - neighbor_object));
		relative_depth_delta = max(
			relative_depth_delta,
			abs(center_depth + neighbor_view.z) / max(center_depth, 0.25)
		);
		vec3 neighbor_normal = decode_view_normal(neighbor_uv);
		normal_delta = max(
			normal_delta,
			1.0 - clamp(dot(center_view_normal, neighbor_normal), -1.0, 1.0)
		);
	}

	float depth_edge = smoothstep(
		depth_threshold,
		depth_threshold * 2.35,
		relative_depth_delta
	) * neighbor_object_max;
	float silhouette_edge = max(silhouette_delta, depth_edge);
	float inner_edge = smoothstep(
		normal_threshold,
		normal_threshold * 2.15,
		normal_delta
	) * center_object * (1.0 - silhouette_edge);

	// Hatch lines are projected from reconstructed world position, not screen
	// pixels. They stay attached to the miniature as the camera moves.
	vec3 weights = triplanar_weights(center_world_normal);
	float breakup = triplanar_breakup(center_world, weights);
	float keep_line = smoothstep(breakup_cutoff, breakup_cutoff + 0.19, breakup);
	float primary_hatch = triplanar_hatch(
		center_world,
		weights,
		vec2(0.88, 0.48),
		hatch_frequency,
		hatch_line_width
	);
	float cross_hatch = triplanar_hatch(
		center_world + vec3(0.07, 0.11, -0.04),
		weights,
		vec2(-0.57, 0.82),
		hatch_frequency * 0.79,
		hatch_line_width * 0.92
	);
	float luminance = dot(scene, vec3(0.2126, 0.7152, 0.0722));
	float shadow_amount = 1.0 - smoothstep(hatch_dark_luma, hatch_light_luma, luminance);
	float deep_shadow = smoothstep(0.52, 0.86, shadow_amount);
	float hatch = (
		primary_hatch * 0.72
		+ cross_hatch * deep_shadow * 0.44
	) * keep_line * shadow_amount * center_object;

	vec3 colored = mix(
		scene,
		ink_color.rgb,
		clamp(silhouette_edge * silhouette_strength, 0.0, 1.0)
	);
	colored = mix(
		colored,
		inner_ink.rgb,
		clamp(inner_edge * inner_edge_strength, 0.0, 1.0)
	);
	colored = mix(
		colored,
		inner_ink.rgb,
		clamp(hatch * hatch_strength, 0.0, 1.0)
	);

	// Unlike hatch lines, the paper texture intentionally stays fixed to the
	// final page. It contains only fine fibres/high-pass grain, no cloud layer.
	float paper = texture(page_texture, SCREEN_UV).r - 0.5;
	colored *= final_tint;
	colored += vec3(paper * paper_strength);

	ALBEDO = clamp(colored, vec3(0.0), vec3(1.0));
}

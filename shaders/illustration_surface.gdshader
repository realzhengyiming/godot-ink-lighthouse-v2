shader_type spatial;
render_mode cull_back, depth_draw_opaque, specular_disabled;

// A matte, softly wrapped surface for the cream stone, rocks and stair pieces.
// Keep global paper fibres and ink outlines in the post pass; this shader only
// prevents the 3D lighting from becoming a hard, glossy "toon" material.
uniform vec4 base_color : source_color = vec4(0.79, 0.75, 0.66, 1.0);
uniform sampler2D paper_texture : repeat_enable, filter_linear_mipmap, hint_default_white;
uniform sampler2D hatch_texture : repeat_enable, filter_linear_mipmap, hint_default_white;
uniform float light_wrap : hint_range(0.0, 1.0) = 0.32;
uniform float shadow_floor : hint_range(0.0, 0.75) = 0.24;
uniform float light_softness : hint_range(0.1, 1.0) = 0.68;
uniform float saturation : hint_range(0.0, 1.25) = 0.82;
uniform float local_grain_strength : hint_range(0.0, 0.08) = 0.012;
uniform float local_grain_scale : hint_range(1.0, 80.0) = 31.0;
// These names intentionally match main.gd's per-material authoring controls.
uniform float stain_strength : hint_range(0.0, 0.2) = 0.04;
uniform float hatch_amount : hint_range(0.0, 1.0) = 0.3;
uniform float texture_scale : hint_range(0.05, 4.0) = 0.72;
uniform vec4 local_ink_color : source_color = vec4(0.19, 0.23, 0.23, 1.0);
uniform float local_hatch_frequency : hint_range(1.0, 24.0) = 7.8;

varying vec3 local_position;
varying vec3 local_normal;

float hash31(vec3 p) {
	p = fract(p * 0.1031);
	p += dot(p, p.yzx + 33.33);
	return fract((p.x + p.y) * p.z);
}

float local_ink_line(vec2 point, vec2 direction, float frequency) {
	float phase = dot(point, normalize(direction)) * frequency * PI;
	float wave = abs(sin(phase));
	float antialias = max(fwidth(phase) * 0.38, 0.018);
	return 1.0 - smoothstep(0.09, 0.09 + antialias, wave);
}

void vertex() {
	local_position = VERTEX;
	local_normal = NORMAL;
}

void fragment() {
	// Very small object-space pigment variation.  It follows the mesh and has
	// no broad/low-frequency component, so it cannot create cloudy blotches.
	float pigment = hash31(floor(local_position * local_grain_scale)) - 0.5;
	vec3 weights = pow(abs(normalize(local_normal)), vec3(6.0));
	weights /= max(weights.x + weights.y + weights.z, 0.0001);
	vec3 p = local_position * max(texture_scale, 0.05);
	float paper = dot(
		vec3(
			texture(paper_texture, p.zy).r,
			texture(paper_texture, p.xz + vec2(0.31, 0.17)).r,
			texture(paper_texture, p.xy + vec2(0.63, 0.47)).r
		),
		weights
	) - 0.5;
	float breakup = dot(
		vec3(
			texture(hatch_texture, p.zy * 0.31).r,
			texture(hatch_texture, p.xz * 0.31 + vec2(0.23, 0.41)).r,
			texture(hatch_texture, p.xy * 0.31 + vec2(0.57, 0.09)).r
		),
		weights
	);
	float primary_hatch = dot(
		vec3(
			local_ink_line(p.zy, vec2(0.87, 0.49), local_hatch_frequency),
			local_ink_line(p.xz, vec2(0.87, 0.49), local_hatch_frequency),
			local_ink_line(p.xy, vec2(0.87, 0.49), local_hatch_frequency)
		),
		weights
	);
	float hatch_keep = smoothstep(0.43, 0.62, breakup);
	float local_hatch = primary_hatch * hatch_keep * hatch_amount * 0.30;
	float material_variation = pigment * local_grain_strength + paper * stain_strength * 0.12;
	vec3 color = base_color.rgb * (1.0 + material_variation);
	color = mix(color, local_ink_color.rgb, local_hatch);
	float gray = dot(color, vec3(0.2126, 0.7152, 0.0722));
	ALBEDO = mix(vec3(gray), color, saturation);
	ROUGHNESS = 1.0;
	METALLIC = 0.0;
}

void light() {
	// Wrapped Lambert keeps the unlit side legible like a light watercolor
	// wash, while DirectionalLight3D attenuation still supplies real shadows.
	float ndotl = dot(NORMAL, LIGHT);
	float wrapped = clamp((ndotl + light_wrap) / (1.0 + light_wrap), 0.0, 1.0);
	float softened = smoothstep(0.0, light_softness, wrapped);
	float diffuse = mix(shadow_floor, 1.0, softened);
	DIFFUSE_LIGHT += diffuse * ATTENUATION * LIGHT_COLOR / PI;
}

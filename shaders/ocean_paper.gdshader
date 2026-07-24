shader_type spatial;
render_mode cull_back, depth_draw_opaque, diffuse_lambert, specular_disabled;

// The ocean is intentionally a quiet, nearly flat sheet.  Its only material
// variation is a tiny world-anchored weave; the visible page fibre is applied
// uniformly in the final post pass.
uniform vec4 ocean_color : source_color = vec4(0.102, 0.196, 0.300, 1.0);
uniform float micro_variation : hint_range(0.0, 0.04) = 0.006;
uniform float weave_scale : hint_range(2.0, 100.0) = 43.0;

varying vec3 world_position;

void vertex() {
	world_position = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float thread_a = sin((world_position.x * 1.07 + world_position.z * 0.19) * weave_scale);
	float thread_b = sin((world_position.z * 0.93 - world_position.x * 0.13) * weave_scale * 1.37);
	float weave = thread_a * thread_b * 0.5;
	ALBEDO = ocean_color.rgb * (1.0 + weave * micro_variation);
	ROUGHNESS = 1.0;
	METALLIC = 0.0;
}

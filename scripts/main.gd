extends Control

const INTERNAL_SIZE := Vector2i(2048, 3072)
const OUTPUT_SIZE := Vector2i(1024, 1536)
const MODEL_PATH := "res://assets/lighthouse_v2.glb"
const SURFACE_SHADER_PATH := "res://shaders/illustration_surface.gdshader"
const OCEAN_SHADER_PATH := "res://shaders/ocean_paper.gdshader"
const POST_SHADER_PATH := "res://shaders/ink_postprocess.gdshader"
const SHORELINE_WAVE_SYSTEM_PATH := "res://scripts/shoreline_wave_system.gd"
const PAPER_TEXTURE_PATH := "res://textures/paper_fibers.png"
const PAGE_TEXTURE_PATH := "res://textures/page_paper.png"
const HATCH_TEXTURE_PATH := "res://textures/hatch_broken.png"
const SHORELINE_FIELD_PATH := "res://textures/shoreline_field.png"
const LAYING_CAT_MESH_PATH := "res://assets/characters/male_laying_pose_mesh.res"
const LAYING_CAT_TEXTURE_PATH := "res://assets/characters/male_laying_pose_0.png"
## Baked lying length ≈ door height (0.94) at scale 1.
const LAYING_CAT_UNIFORM_SCALE := 1.15
## Flat sand beside the stairs — clear view of the sky.
const LAYING_CAT_POSITION := Vector3(-0.55, 0.2, 2.15)
const LAYING_CAT_YAW_DEGREES := 55.0
const ORBIT_TARGET := Vector3(0.0, 3.7, 0.0)
const ORBIT_RADIUS := 24.01125
const DEFAULT_CAMERA_YAW_DEGREES := 45.0
const DEFAULT_CAMERA_PITCH_DEGREES := 24.0882
const DEFAULT_CAMERA_VERTICAL_OFFSET := 0.0
const MIN_CAMERA_PITCH_DEGREES := 15.0
const MAX_CAMERA_PITCH_DEGREES := 55.0
const ORBIT_YAW_SENSITIVITY := 0.18
const ORBIT_PITCH_SENSITIVITY := 0.14

const COLORS := {
	"ocean": Color("#1c3e6b"),
	"ink": Color("#152b38"),
	"tower": Color("#c9c1ad"),
	"tower_shadow": Color("#aaa58f"),
	"sand": Color("#b9ad93"),
	"stone": Color("#7d817d"),
	"stone_light": Color("#98998f"),
	"roof": Color("#586873"),
	"lamp": Color("#d5c27c"),
	"grass": Color("#485e5b"),
}

var render_viewport: SubViewport
var scene_root: Node3D
var diorama: Node3D
var camera: Camera3D
var preview: TextureRect
var _camera_size := 42.0
var _orbit_degrees := -12.0
var _camera_yaw_degrees := DEFAULT_CAMERA_YAW_DEGREES
var _camera_pitch_degrees := DEFAULT_CAMERA_PITCH_DEGREES
var _dragging := false
var _surface_shader: Shader
var _paper_texture: Texture2D
var _page_texture: Texture2D
var _hatch_texture: Texture2D
var _shoreline_field: Texture2D
var _material_cache: Dictionary = {}
var _capture_mode := false
var _mouse_smoke_mode := false
var _capture_waves_enabled := true
var _capture_wave_time := 1.06
var shoreline_waves: Node3D


func _ready() -> void:
	# This full-window Control is only a render host.  It must not consume
	# pointer events before the orbit controller can see them.
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var user_args := OS.get_cmdline_user_args()
	_capture_mode = "--capture" in user_args
	_mouse_smoke_mode = "--mouse-smoke" in user_args
	_capture_waves_enabled = not "--waves-off" in user_args
	for argument in user_args:
		if argument.begins_with("--wave-time="):
			_capture_wave_time = argument.trim_prefix("--wave-time=").to_float()
		elif argument.begins_with("--orbit="):
			_orbit_degrees = argument.trim_prefix("--orbit=").to_float()
		elif argument.begins_with("--camera-yaw="):
			_camera_yaw_degrees = argument.trim_prefix("--camera-yaw=").to_float()
		elif argument.begins_with("--camera-pitch="):
			_camera_pitch_degrees = clampf(
				argument.trim_prefix("--camera-pitch=").to_float(),
				MIN_CAMERA_PITCH_DEGREES,
				MAX_CAMERA_PITCH_DEGREES
			)
	_surface_shader = load(SURFACE_SHADER_PATH)
	_paper_texture = load(PAPER_TEXTURE_PATH)
	_page_texture = load(PAGE_TEXTURE_PATH)
	_hatch_texture = load(HATCH_TEXTURE_PATH)
	_shoreline_field = load(SHORELINE_FIELD_PATH)
	_setup_render_viewport()
	_setup_world()
	_setup_preview()
	if not _capture_mode and not _mouse_smoke_mode:
		SceneCycle.attach_hint(self, get_tree())

	if _mouse_smoke_mode:
		call_deferred("_run_mouse_orbit_smoke")
	elif _capture_mode:
		call_deferred("_capture_render")


func _input(event: InputEvent) -> void:
	# Batch captures must be deterministic even if the user moves or clicks
	# the mouse while the temporary render window has focus.
	if _capture_mode:
		return
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT:
			_dragging = event.pressed
		elif event.button_index == MOUSE_BUTTON_WHEEL_UP and event.pressed:
			_camera_size = maxf(24.0, _camera_size - 1.0)
			camera.size = _camera_size
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN and event.pressed:
			_camera_size = minf(52.0, _camera_size + 1.0)
			camera.size = _camera_size
	elif event is InputEventMouseMotion:
		var left_button_is_down: bool = (
			_dragging
			or (
				event.button_mask
				& MOUSE_BUTTON_MASK_LEFT
			) != 0
		)
		if left_button_is_down:
			_camera_yaw_degrees = wrapf(
				_camera_yaw_degrees
				- event.relative.x * ORBIT_YAW_SENSITIVITY,
				-180.0,
				180.0
			)
			_camera_pitch_degrees = clampf(
				_camera_pitch_degrees
				- event.relative.y * ORBIT_PITCH_SENSITIVITY,
				MIN_CAMERA_PITCH_DEGREES,
				MAX_CAMERA_PITCH_DEGREES
			)
			_update_orbit_camera()
	elif event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_LEFT:
				SceneCycle.switch(get_tree(), -1)
			KEY_RIGHT:
				SceneCycle.switch(get_tree(), 1)
			KEY_R:
				_camera_size = 42.0
				_orbit_degrees = -12.0
				_camera_yaw_degrees = DEFAULT_CAMERA_YAW_DEGREES
				_camera_pitch_degrees = DEFAULT_CAMERA_PITCH_DEGREES
				camera.size = _camera_size
				diorama.rotation_degrees.y = _orbit_degrees
				_update_orbit_camera()
			KEY_W:
				if shoreline_waves != null:
					shoreline_waves.toggle_wave_enabled()
			KEY_SPACE:
				if shoreline_waves != null:
					shoreline_waves.toggle_wave_paused()
			KEY_T:
				if shoreline_waves != null:
					shoreline_waves.restart_simulation()


func _setup_render_viewport() -> void:
	render_viewport = SubViewport.new()
	render_viewport.name = "HighResolutionIllustrationViewport"
	render_viewport.size = INTERNAL_SIZE
	render_viewport.own_world_3d = true
	render_viewport.transparent_bg = false
	render_viewport.msaa_3d = Viewport.MSAA_4X
	render_viewport.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
	render_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(render_viewport)

	scene_root = Node3D.new()
	scene_root.name = "IllustrationWorld"
	render_viewport.add_child(scene_root)


func _setup_world() -> void:
	_setup_environment()
	_setup_ocean()
	_setup_diorama()
	_setup_shoreline_waves()
	_setup_lighting()
	_setup_camera()
	_setup_postprocess()


func _setup_environment() -> void:
	var world_environment := WorldEnvironment.new()
	world_environment.name = "MutedPaperEnvironment"
	var environment := Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.background_color = COLORS["ocean"]
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color("#d9d5ca")
	environment.ambient_light_energy = 0.72
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	environment.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	environment.tonemap_exposure = 0.96
	environment.adjustment_enabled = true
	environment.adjustment_brightness = 1.01
	environment.adjustment_contrast = 0.97
	environment.adjustment_saturation = 0.86
	environment.ssao_enabled = true
	environment.ssao_radius = 0.65
	environment.ssao_intensity = 0.26
	world_environment.environment = environment
	scene_root.add_child(world_environment)


func _setup_ocean() -> void:
	var ocean := MeshInstance3D.new()
	ocean.name = "InfinitePaperOcean"
	var plane := PlaneMesh.new()
	plane.size = Vector2(1000.0, 1000.0)
	ocean.mesh = plane
	ocean.position.y = -0.68
	ocean.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	var material := ShaderMaterial.new()
	material.shader = load(OCEAN_SHADER_PATH)
	material.set_shader_parameter("ocean_color", COLORS["ocean"])
	ocean.material_override = material
	scene_root.add_child(ocean)

	# At this large orthographic size, the bottom-most rays can originate below
	# the shadow receiver. A second, deeper sheet keeps the page continuous
	# without introducing a horizon or a differently colored clear background.
	var backdrop := MeshInstance3D.new()
	backdrop.name = "DeepContinuousPaperOcean"
	var backdrop_plane := PlaneMesh.new()
	backdrop_plane.size = Vector2(5000.0, 5000.0)
	backdrop.mesh = backdrop_plane
	backdrop.position.y = -30.0
	backdrop.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	backdrop.material_override = material
	scene_root.add_child(backdrop)


func _setup_diorama() -> void:
	diorama = Node3D.new()
	diorama.name = "CenteredDiorama"
	diorama.position = Vector3(-0.4, -0.1, 0.0)
	diorama.rotation_degrees.y = _orbit_degrees
	diorama.scale = Vector3(0.92, 1.0, 0.92)
	scene_root.add_child(diorama)

	var packed_scene := load(MODEL_PATH) as PackedScene
	if packed_scene == null:
		push_error("Could not load custom lighthouse model: %s" % MODEL_PATH)
		return
	var lighthouse := packed_scene.instantiate()
	lighthouse.name = "CustomReferenceLighthouse"
	_style_model_tree(lighthouse)
	diorama.add_child(lighthouse)
	_setup_laying_cat()


func _setup_laying_cat() -> void:
	var mesh := load(LAYING_CAT_MESH_PATH) as Mesh
	if mesh == null:
		push_error("Could not load laying cat mesh: %s" % LAYING_CAT_MESH_PATH)
		return

	var cat := Node3D.new()
	cat.name = "LayingSkyCat"
	cat.position = LAYING_CAT_POSITION
	cat.rotation_degrees = Vector3(0.0, LAYING_CAT_YAW_DEGREES, 0.0)
	cat.scale = Vector3.ONE * LAYING_CAT_UNIFORM_SCALE
	diorama.add_child(cat)

	var mesh_instance := MeshInstance3D.new()
	mesh_instance.name = "LayingCatMesh"
	mesh_instance.mesh = mesh
	mesh_instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	mesh_instance.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
	mat.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	mat.roughness = 1.0
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.albedo_texture = load(LAYING_CAT_TEXTURE_PATH)
	mesh_instance.material_override = mat

	var local_aabb: AABB = mesh.get_aabb()
	mesh_instance.position.y = -local_aabb.position.y
	cat.add_child(mesh_instance)

	var world_aabb: AABB = mesh_instance.global_transform * mesh_instance.get_aabb()
	var island_top_world_y := diorama.global_position.y + 0.17
	cat.global_position.y += island_top_world_y - world_aabb.position.y


func _setup_shoreline_waves() -> void:
	var wave_system_script := load(SHORELINE_WAVE_SYSTEM_PATH) as Script
	if wave_system_script == null:
		push_error("Could not load shoreline wave controller.")
		return

	shoreline_waves = wave_system_script.new()
	shoreline_waves.name = "StylizedShorelineWaveSystem"
	diorama.add_child(shoreline_waves)
	var droplet_material := _illustration_material(
		Color("#a4ada8"),
		0.012,
		0.06,
		0.58
	)
	shoreline_waves.setup(
		_shoreline_field,
		_hatch_texture,
		_page_texture,
		droplet_material,
		_capture_mode,
		_capture_wave_time
	)
	if not _capture_waves_enabled:
		shoreline_waves.set_wave_enabled(false)


func _setup_lighting() -> void:
	var sun := DirectionalLight3D.new()
	sun.name = "LowEditorialKey"
	sun.light_color = Color("#efe6d3")
	sun.light_energy = 1.0
	sun.light_specular = 0.0
	sun.shadow_enabled = true
	sun.shadow_opacity = 0.58
	sun.light_angular_distance = 1.15
	sun.directional_shadow_max_distance = 400.0
	sun.rotation_degrees = Vector3(-29.0, -52.0, -8.0)
	scene_root.add_child(sun)


func _setup_camera() -> void:
	camera = Camera3D.new()
	camera.name = "CenteredOrthographicCamera"
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = _camera_size
	camera.near = 0.1
	camera.far = 1000.0
	camera.position = Vector3(15.5, 13.5, 15.5)
	camera.h_offset = -0.5
	camera.v_offset = DEFAULT_CAMERA_VERTICAL_OFFSET
	camera.current = true
	scene_root.add_child(camera)
	_update_orbit_camera()


func _update_orbit_camera() -> void:
	if camera == null:
		return
	var yaw := deg_to_rad(_camera_yaw_degrees)
	var pitch := deg_to_rad(_camera_pitch_degrees)
	var horizontal_radius := ORBIT_RADIUS * cos(pitch)
	camera.position = ORBIT_TARGET + Vector3(
		sin(yaw) * horizontal_radius,
		sin(pitch) * ORBIT_RADIUS,
		cos(yaw) * horizontal_radius
	)
	camera.look_at(ORBIT_TARGET, Vector3.UP)


func _setup_postprocess() -> void:
	var quad := MeshInstance3D.new()
	quad.name = "ThinInkAndPaperPostProcess"
	var mesh := QuadMesh.new()
	mesh.size = Vector2(2.0, 2.0)
	mesh.flip_faces = true
	quad.mesh = mesh
	quad.extra_cull_margin = 16384.0
	quad.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	var material := ShaderMaterial.new()
	material.shader = load(POST_SHADER_PATH)
	material.render_priority = 126
	material.set_shader_parameter(
		"pixel_size",
		Vector2(1.0 / INTERNAL_SIZE.x, 1.0 / INTERNAL_SIZE.y)
	)
	material.set_shader_parameter("paper_texture", _paper_texture)
	material.set_shader_parameter("page_texture", _page_texture)
	material.set_shader_parameter("hatch_texture", _hatch_texture)
	material.set_shader_parameter("ink_color", COLORS["ink"])
	material.set_shader_parameter("inner_ink", Color("#263c45"))
	material.set_shader_parameter("outline_radius_px", 2.0)
	material.set_shader_parameter("silhouette_strength", 0.96)
	material.set_shader_parameter("normal_threshold", 0.25)
	material.set_shader_parameter("inner_edge_strength", 0.35)
	material.set_shader_parameter("hatch_strength", 0.24)
	material.set_shader_parameter("paper_strength", 0.4)
	quad.material_override = material
	camera.add_child(quad)


func _setup_preview() -> void:
	preview = TextureRect.new()
	preview.name = "ScaledExactRenderPreview"
	preview.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	preview.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	preview.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	preview.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	preview.mouse_filter = Control.MOUSE_FILTER_IGNORE
	preview.texture = render_viewport.get_texture()
	add_child(preview)


func _style_model_tree(node: Node) -> void:
	if node is MeshInstance3D:
		var mesh_node := node as MeshInstance3D
		var lower_name := mesh_node.name.to_lower()
		var color: Color = COLORS["tower"]
		var stain := 0.045
		var hatch := 0.32
		var scale := 0.72

		if _contains_any(lower_name, ["ink", "rail", "window", "door", "frame", "crack"]):
			color = COLORS["ink"]
			stain = 0.015
			hatch = 0.0
		elif _contains_any(lower_name, ["lamp", "glow", "glass"]):
			color = COLORS["lamp"]
			stain = 0.01
			hatch = 0.08
		elif _contains_any(lower_name, ["roof", "cap"]):
			color = COLORS["roof"]
			stain = 0.035
			hatch = 0.36
		elif _contains_any(lower_name, ["rock", "boulder"]):
			color = COLORS["stone"] if hash(lower_name) % 2 == 0 else COLORS["stone_light"]
			stain = 0.075
			hatch = 0.68
			scale = 0.9
		elif _contains_any(lower_name, ["island_side", "mainslab", "cliff"]):
			color = COLORS["stone"]
			stain = 0.07
			hatch = 0.72
			scale = 0.86
		elif _contains_any(lower_name, ["island_top", "ground", "sand"]):
			color = COLORS["sand"]
			stain = 0.06
			hatch = 0.28
			scale = 0.66
		elif _contains_any(lower_name, ["stair", "step", "platform"]):
			color = COLORS["tower_shadow"]
			stain = 0.04
			hatch = 0.42
		elif _contains_any(lower_name, ["grass", "plant"]):
			color = COLORS["grass"]
			stain = 0.02
			hatch = 0.18

		mesh_node.material_override = _illustration_material(color, stain, hatch, scale)
		mesh_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON

	for child in node.get_children():
		_style_model_tree(child)


func _illustration_material(
	color: Color,
	stain_strength: float,
	hatch_amount: float,
	texture_scale: float
) -> ShaderMaterial:
	var key := "%s|%.3f|%.3f|%.3f" % [
		color.to_html(),
		stain_strength,
		hatch_amount,
		texture_scale,
	]
	if _material_cache.has(key):
		return _material_cache[key]

	var material := ShaderMaterial.new()
	material.shader = _surface_shader
	material.set_shader_parameter("base_color", color)
	material.set_shader_parameter("paper_texture", _paper_texture)
	material.set_shader_parameter("hatch_texture", _hatch_texture)
	material.set_shader_parameter("stain_strength", stain_strength)
	material.set_shader_parameter("hatch_amount", hatch_amount)
	material.set_shader_parameter("texture_scale", texture_scale)
	_material_cache[key] = material
	return material


func _contains_any(value: String, needles: Array[String]) -> bool:
	for needle in needles:
		if needle in value:
			return true
	return false


func _capture_render() -> void:
	for frame in 45:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw

	var render_dir := ProjectSettings.globalize_path("res://renders")
	DirAccess.make_dir_recursive_absolute(render_dir)
	var full_path := render_dir.path_join("ink-lighthouse-v2-2x.png")
	var output_path := render_dir.path_join("ink-lighthouse-v2.png")
	var image := render_viewport.get_texture().get_image()
	var full_result := image.save_png(full_path)
	image.resize(OUTPUT_SIZE.x, OUTPUT_SIZE.y, Image.INTERPOLATE_LANCZOS)
	var output_result := image.save_png(output_path)
	print(
		"CAPTURE_FULL=%s FINAL=%s PATH=%s"
		% [error_string(full_result), error_string(output_result), output_path]
	)
	get_tree().quit()


func _run_mouse_orbit_smoke() -> void:
	await get_tree().process_frame
	var starting_yaw := _camera_yaw_degrees
	var starting_pitch := _camera_pitch_degrees

	var press := InputEventMouseButton.new()
	press.button_index = MOUSE_BUTTON_LEFT
	press.pressed = true
	press.position = Vector2(384.0, 576.0)
	Input.parse_input_event(press)

	var drag := InputEventMouseMotion.new()
	drag.position = Vector2(544.0, 516.0)
	drag.relative = Vector2(160.0, -60.0)
	drag.button_mask = MOUSE_BUTTON_MASK_LEFT
	Input.parse_input_event(drag)

	var release := InputEventMouseButton.new()
	release.button_index = MOUSE_BUTTON_LEFT
	release.pressed = false
	release.position = drag.position
	Input.parse_input_event(release)

	await get_tree().process_frame
	var yaw_changed := absf(_camera_yaw_degrees - starting_yaw) > 20.0
	var pitch_changed := _camera_pitch_degrees > starting_pitch + 5.0
	var passed := yaw_changed and pitch_changed and not _dragging
	print(
		"MOUSE_ORBIT_SMOKE=%s YAW=%.3f->%.3f PITCH=%.3f->%.3f"
		% [
			"OK" if passed else "FAILED",
			starting_yaw,
			_camera_yaw_degrees,
			starting_pitch,
			_camera_pitch_degrees,
		]
	)
	get_tree().quit(0 if passed else 2)

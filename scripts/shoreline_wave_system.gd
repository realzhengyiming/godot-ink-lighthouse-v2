class_name ShorelineWaveSystem3D
extends Node3D

const WAVE_SHADER_PATH := "res://shaders/shoreline_waves.gdshader"
const WATER_LOCAL_Y := -0.565
const WAVE_PERIOD := 2.35
const FIRST_IMPACT_TIME := 0.72
const DROPLET_POOL_SIZE := 36
const DROPLET_GRAVITY := Vector3(0.0, -2.8, 0.0)
const RANDOM_SEED := 7207

# These points follow the visible and reverse sides of the baked shoreline.
# They are local to the diorama, so rotating the island also rotates every
# splash and keeps it attached to the correct rocks.
const SHORE_MARKERS := [
	Vector3(-4.45, -0.530, 2.83),
	Vector3(-2.89, -0.530, 3.75),
	Vector3(-0.83, -0.530, 4.16),
	Vector3(1.44, -0.530, 4.23),
	Vector3(3.61, -0.530, 3.60),
	Vector3(4.85, -0.530, 2.12),
	Vector3(5.03, -0.530, 1.19),
	Vector3(4.86, -0.530, -0.72),
	Vector3(3.70, -0.530, -2.40),
	Vector3(1.95, -0.530, -3.09),
	Vector3(-0.24, -0.530, -3.34),
	Vector3(-2.20, -0.530, -3.12),
	Vector3(-3.84, -0.530, -2.19),
	Vector3(-4.82, -0.530, -0.83),
	Vector3(-5.15, -0.530, 1.07),
]

const SPLASH_SEQUENCE := [
	2, 4, 1, 5, 3, 0, 6, 9, 11, 13, 8, 10, 12, 14, 7,
]

var _wave_material: ShaderMaterial
var _elapsed_time := 0.0
var _next_impact_time := FIRST_IMPACT_TIME
var _impact_index := 0
var _enabled := true
var _paused := false
var _capture_mode := false
var _random := RandomNumberGenerator.new()
var _droplets: Array[Dictionary] = []
var _shore_markers: Array[Vector3] = []
var _water_local_y := WATER_LOCAL_Y
var _splash_sequence: Array[int] = []


func setup(
	shoreline_field: Texture2D,
	breakup_texture: Texture2D,
	page_texture: Texture2D,
	droplet_material: Material,
	capture_mode: bool,
	capture_time: float = 2.55,
	shore_markers: Array = [],
	water_local_y: float = WATER_LOCAL_Y
) -> void:
	_capture_mode = capture_mode
	_water_local_y = water_local_y
	_shore_markers.clear()
	if shore_markers.is_empty():
		for marker in SHORE_MARKERS:
			_shore_markers.append(marker)
	else:
		for marker in shore_markers:
			_shore_markers.append(marker as Vector3)
	_splash_sequence.clear()
	for index in _shore_markers.size():
		# Rotate through markers with a scrambled stride so impacts are not
		# walking the perimeter in boring order.
		_splash_sequence.append((index * 3) % _shore_markers.size())
	_create_wave_overlay(shoreline_field, breakup_texture, page_texture)
	_create_droplet_pool(droplet_material)
	restart_simulation()

	if _capture_mode:
		# Automated captures use an explicit phase. Reconstruct the most recent
		# ballistic burst when it is still alive, so arbitrary QA frames remain
		# deterministic rather than depending on wall-clock timing.
		_elapsed_time = maxf(capture_time, 0.0)
		if _elapsed_time >= FIRST_IMPACT_TIME:
			var completed_impact := int(floor(
				(_elapsed_time - FIRST_IMPACT_TIME) / WAVE_PERIOD
			))
			var impact_time := (
				FIRST_IMPACT_TIME + completed_impact * WAVE_PERIOD
			)
			var splash_age := _elapsed_time - impact_time
			_random.seed = RANDOM_SEED + completed_impact * 97
			if splash_age <= 0.92 and not _splash_sequence.is_empty():
				var marker_index: int = _splash_sequence[
					completed_impact % _splash_sequence.size()
				]
				_spawn_impact_cluster(marker_index, splash_age)
			_impact_index = completed_impact + 1
			_next_impact_time = impact_time + WAVE_PERIOD
		_update_wave_uniform()
		_paused = true


func _process(delta: float) -> void:
	if not _enabled or _paused or _wave_material == null:
		return

	_elapsed_time += delta
	_update_wave_uniform()

	while _elapsed_time >= _next_impact_time and not _splash_sequence.is_empty():
		var marker_index: int = _splash_sequence[
			_impact_index % _splash_sequence.size()
		]
		_spawn_impact_cluster(marker_index)
		_impact_index += 1
		_next_impact_time += WAVE_PERIOD

	_update_droplets(delta)


func set_wave_enabled(value: bool) -> void:
	_enabled = value
	visible = value


func toggle_wave_enabled() -> bool:
	set_wave_enabled(not _enabled)
	return _enabled


func set_wave_paused(value: bool) -> void:
	_paused = value


func toggle_wave_paused() -> bool:
	set_wave_paused(not _paused)
	return _paused


func restart_simulation() -> void:
	_random.seed = RANDOM_SEED
	_elapsed_time = 0.0
	_next_impact_time = FIRST_IMPACT_TIME
	_impact_index = 0
	_paused = false
	for state in _droplets:
		_deactivate_droplet(state)
	_update_wave_uniform()


func is_wave_enabled() -> bool:
	return _enabled


func is_wave_paused() -> bool:
	return _paused


func _create_wave_overlay(
	shoreline_field: Texture2D,
	breakup_texture: Texture2D,
	page_texture: Texture2D
) -> void:
	var overlay := MeshInstance3D.new()
	overlay.name = "AnimatedBrokenShoreLines"
	var plane := PlaneMesh.new()
	plane.size = Vector2(16.0, 16.0)
	overlay.mesh = plane
	overlay.position.y = _water_local_y
	overlay.extra_cull_margin = 64.0
	overlay.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	_wave_material = ShaderMaterial.new()
	_wave_material.shader = load(WAVE_SHADER_PATH)
	# The principal paper/ink post-process is 126.  The transparent water line
	# is drawn afterwards and applies page grain itself.
	_wave_material.render_priority = 127
	_wave_material.set_shader_parameter("shoreline_field", shoreline_field)
	_wave_material.set_shader_parameter("breakup_texture", breakup_texture)
	_wave_material.set_shader_parameter("page_texture", page_texture)
	_wave_material.set_shader_parameter("wave_time", 0.0)
	overlay.material_override = _wave_material
	add_child(overlay)


func _create_droplet_pool(droplet_material: Material) -> void:
	var droplet_mesh := SphereMesh.new()
	droplet_mesh.radius = 0.075
	droplet_mesh.height = 0.260
	droplet_mesh.radial_segments = 6
	droplet_mesh.rings = 3
	droplet_mesh.material = droplet_material

	for index in DROPLET_POOL_SIZE:
		var droplet := MeshInstance3D.new()
		droplet.name = "LowPolyFoamDrop_%02d" % (index + 1)
		droplet.mesh = droplet_mesh
		droplet.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		droplet.visible = false
		add_child(droplet)
		_droplets.append({
			"node": droplet,
			"active": false,
			"origin": Vector3.ZERO,
			"velocity": Vector3.ZERO,
			"age": 0.0,
			"lifetime": 0.6,
			"size": 1.0,
		})


func _spawn_impact_cluster(marker_index: int, pre_age: float = 0.0) -> void:
	if _shore_markers.is_empty():
		return
	_spawn_splash(marker_index, pre_age, 1.0)
	_spawn_splash(
		(marker_index + 1) % _shore_markers.size(),
		pre_age,
		0.45
	)
	# A quieter opposite-side break remains visible when the camera orbits
	# around to the back of the island.
	_spawn_splash(
		(
			marker_index
			+ int(_shore_markers.size() / 2)
		) % _shore_markers.size(),
		pre_age,
		0.32
	)


func _spawn_splash(
	marker_index: int,
	pre_age: float = 0.0,
	intensity: float = 1.0
) -> void:
	var marker: Vector3 = _shore_markers[marker_index % _shore_markers.size()]
	var outward := Vector3(marker.x, 0.0, marker.z).normalized()
	var tangent := Vector3(-outward.z, 0.0, outward.x)
	var droplet_count := maxi(
		3,
		int(round(_random.randi_range(9, 12) * intensity))
	)

	for _drop_index in droplet_count:
		var state := _find_free_droplet()
		if state.is_empty():
			break

		var tangent_offset := _random.randf_range(-0.34, 0.34)
		var outward_speed := _random.randf_range(0.32, 0.72)
		var tangent_speed := _random.randf_range(-0.26, 0.26)
		var upward_speed := _random.randf_range(1.05, 1.55)
		state["active"] = true
		state["origin"] = (
			marker
			+ tangent * tangent_offset
			+ outward * _random.randf_range(0.16, 0.30)
		)
		state["velocity"] = (
			outward * outward_speed
			+ tangent * tangent_speed
			+ Vector3.UP * upward_speed
		)
		state["age"] = pre_age * _random.randf_range(0.78, 1.16)
		state["lifetime"] = _random.randf_range(0.62, 0.92)
		state["size"] = _random.randf_range(0.78, 1.24) * lerpf(
			0.82,
			1.0,
			intensity
		)
		var node := state["node"] as MeshInstance3D
		node.visible = true

	_update_droplets(0.0)


func _find_free_droplet() -> Dictionary:
	for state in _droplets:
		if not bool(state["active"]):
			return state
	return {}


func _update_droplets(delta: float) -> void:
	for state in _droplets:
		if not bool(state["active"]):
			continue

		state["age"] = float(state["age"]) + delta
		var age := float(state["age"])
		var lifetime := float(state["lifetime"])
		var normalized_age := age / maxf(lifetime, 0.001)
		if normalized_age >= 1.0:
			_deactivate_droplet(state)
			continue

		var origin := state["origin"] as Vector3
		var velocity := state["velocity"] as Vector3
		var position_now := (
			origin
			+ velocity * age
			+ DROPLET_GRAVITY * (0.5 * age * age)
		)
		if position_now.y <= _water_local_y + 0.005 and age > 0.16:
			_deactivate_droplet(state)
			continue

		var growth := pow(
			maxf(sin(normalized_age * PI), 0.0),
			0.42
		)
		var base_size := float(state["size"]) * growth
		var node := state["node"] as MeshInstance3D
		node.position = position_now
		node.scale = Vector3(
			base_size * 0.82,
			base_size * (1.08 + absf(velocity.y) * 0.22),
			base_size * 0.82
		)


func _deactivate_droplet(state: Dictionary) -> void:
	state["active"] = false
	state["age"] = 0.0
	var node := state["node"] as MeshInstance3D
	node.visible = false
	node.scale = Vector3.ZERO


func _update_wave_uniform() -> void:
	if _wave_material != null:
		_wave_material.set_shader_parameter(
			"wave_time",
			fmod(_elapsed_time, 4096.0)
		)

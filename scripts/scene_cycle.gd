class_name SceneCycle
extends RefCounted

## Left/right switching across lighthouse, house, and four extra dioramas.

const SCENES: PackedStringArray = [
	"res://main.tscn",
	"res://house_lighthouse_pipeline.tscn",
	"res://scene_01_teahouse.tscn",
	"res://scene_02_windmill.tscn",
	"res://scene_03_onsen.tscn",
	"res://scene_04_balloon.tscn",
]

const LABELS: PackedStringArray = [
	"1/6  Lighthouse",
	"2/6  House",
	"3/6  Teahouse",
	"4/6  Windmill",
	"5/6  Onsen",
	"6/6  Balloon",
]


static func current_index(tree: SceneTree) -> int:
	var path := ""
	if tree.current_scene != null:
		path = tree.current_scene.scene_file_path
	for index in SCENES.size():
		if SCENES[index] == path:
			return index
	return 0


static func label_for_tree(tree: SceneTree) -> String:
	return LABELS[current_index(tree)]


static func switch(tree: SceneTree, direction: int) -> void:
	var index := current_index(tree)
	var next := posmod(index + direction, SCENES.size())
	if next == index:
		return
	tree.change_scene_to_file(SCENES[next])


static func attach_hint(host: Control, tree: SceneTree) -> Label:
	var hint := Label.new()
	hint.name = "SceneCycleHint"
	hint.text = "%s\n← → switch scene" % label_for_tree(tree)
	hint.set_anchors_preset(Control.PRESET_TOP_LEFT)
	hint.offset_left = 16.0
	hint.offset_top = 12.0
	hint.offset_right = 520.0
	hint.offset_bottom = 72.0
	hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	hint.add_theme_font_size_override("font_size", 18)
	hint.add_theme_color_override("font_color", Color(0.92, 0.9, 0.86, 0.92))
	hint.add_theme_color_override("font_shadow_color", Color(0.05, 0.08, 0.1, 0.65))
	hint.add_theme_constant_override("shadow_offset_x", 1)
	hint.add_theme_constant_override("shadow_offset_y", 1)
	host.add_child(hint)
	return hint

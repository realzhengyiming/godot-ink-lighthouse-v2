import bpy
from pathlib import Path
import mathutils

bpy.ops.wm.read_factory_settings(use_empty=True)
fbx = Path(r"assets/characters/male_laying_pose.fbx").resolve()
out = Path(r"assets/characters/male_laying_pose.glb").resolve()
bpy.ops.import_scene.fbx(filepath=str(fbx), automatic_bone_orientation=True)

arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
mesh = next(o for o in bpy.context.scene.objects if o.type == "MESH")

print("ACTIONS", list(bpy.data.actions.keys()))
print("ARM_ANIMATION", arm.animation_data)
if arm.animation_data and arm.animation_data.action:
    print("ACTIVE_ACTION", arm.animation_data.action.name)

# Ensure pose is from action — scrub middle of action
action = None
if arm.animation_data and arm.animation_data.action:
    action = arm.animation_data.action
elif bpy.data.actions:
    action = bpy.data.actions[0]
    if arm.animation_data is None:
        arm.animation_data_create()
    arm.animation_data.action = action

if action:
    frame_start = int(action.frame_range[0])
    frame_end = int(action.frame_range[1])
    frame = frame_start if frame_end <= frame_start else (frame_start + frame_end) // 2
    print("FRAME_RANGE", action.frame_range, "USE", frame)
    bpy.context.scene.frame_set(frame)
else:
    print("NO_ACTION")
    bpy.context.scene.frame_set(1)

# Make armature pose real
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='POSE')
bpy.ops.pose.select_all(action='SELECT')
bpy.ops.pose.visual_transform_apply()
bpy.ops.object.mode_set(mode='OBJECT')
bpy.context.view_layer.update()

# Apply armature as posed mesh
bpy.ops.object.select_all(action="DESELECT")
mesh.select_set(True)
bpy.context.view_layer.objects.active = mesh
for mod in list(mesh.modifiers):
    if mod.type == "ARMATURE":
        bpy.ops.object.modifier_apply(modifier=mod.name)

bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
bpy.ops.object.delete()

def bounds(obj):
    min_v = mathutils.Vector((1e9, 1e9, 1e9))
    max_v = mathutils.Vector((-1e9, -1e9, -1e9))
    for corner in obj.bound_box:
        w = obj.matrix_world @ mathutils.Vector(corner)
        min_v = mathutils.Vector((min(min_v.x, w.x), min(min_v.y, w.y), min(min_v.z, w.z)))
        max_v = mathutils.Vector((max(max_v.x, w.x), max(max_v.y, w.y), max(max_v.z, w.z)))
    return min_v, max_v

min_v, max_v = bounds(mesh)
size = max_v - min_v
longest = max(size.x, size.y, size.z)
print("POSED", size, "longest", longest)
scale = 0.94 / max(longest, 1e-9)
mesh.scale = (scale, scale, scale)
bpy.context.view_layer.objects.active = mesh
mesh.select_set(True)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

min_v, max_v = bounds(mesh)
mesh.location.z -= min_v.z
bpy.context.view_layer.update()
min_v, max_v = bounds(mesh)
print("FINAL", max_v - min_v, "min", min_v)

# If still "standing tall" (Z dominant and > 2x X), rotate to lie on back.
size = max_v - min_v
if size.z > size.x * 1.5 and size.z > size.y * 1.5:
    print("ROTATE_TO_LIE")
    mesh.rotation_euler[0] = -1.57079632679  # -90 deg X: stand -> lie
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    min_v, max_v = bounds(mesh)
    mesh.location.z -= min_v.z
    bpy.context.view_layer.update()
    min_v, max_v = bounds(mesh)
    print("AFTER_LIE", max_v - min_v, "min", min_v)

bpy.ops.export_scene.gltf(
    filepath=str(out),
    export_format="GLB",
    export_animations=False,
    export_yup=True,
    export_apply=True,
)
print("WROTE", out)

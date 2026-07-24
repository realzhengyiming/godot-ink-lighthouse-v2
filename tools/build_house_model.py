"""Build the floating wooden house used by the cream-paper ink scene.

Procedural block modeling (boxes, cylinders, planks), not point clouds.
Semantic mesh names let Godot assign illustration materials.

Blender coordinates:
    +Z = up
    -Y = visual front of the cabin (door / window face the camera)
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parent.parent
DEFAULT_OUTPUT = PROJECT_ROOT / "assets" / "floating_house_v1.glb"
RNG_SEED = 9041


def clean_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)


def make_material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float = 0.0,
    roughness: float = 0.9,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    bsdf = next(
        (node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"),
        None,
    )
    if bsdf is None:
        bsdf = material.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return material


def assign_material(obj: bpy.types.Object, material: bpy.types.Material) -> None:
    if obj.type == "MESH":
        obj.data.materials.clear()
        obj.data.materials.append(material)


def create_root(name: str, parent: bpy.types.Object | None = None) -> bpy.types.Object:
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.parent = parent
    return root


def create_box(
    name: str,
    location: tuple[float, float, float],
    dimensions: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    rotation_z: float = 0.0,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=location,
        rotation=(0.0, 0.0, rotation_z),
    )
    obj = bpy.context.object
    obj.name = name
    if obj.data is not None:
        obj.data.name = f"{name}_Mesh"
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign_material(obj, material)
    obj.parent = parent
    return obj


def create_cylinder(
    name: str,
    location: tuple[float, float, float],
    radius: float,
    depth: float,
    material: bpy.types.Material,
    *,
    vertices: int = 10,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        end_fill_type="NGON",
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.object
    obj.name = name
    if obj.data is not None:
        obj.data.name = f"{name}_Mesh"
    assign_material(obj, material)
    obj.parent = parent
    return obj


def create_torus(
    name: str,
    location: tuple[float, float, float],
    major_radius: float,
    minor_radius: float,
    material: bpy.types.Material,
    *,
    major_segments: int = 20,
    minor_segments: int = 6,
    rotation: tuple[float, float, float] = (math.pi * 0.5, 0.0, 0.0),
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_radius,
        minor_radius=minor_radius,
        major_segments=major_segments,
        minor_segments=minor_segments,
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.object
    obj.name = name
    if obj.data is not None:
        obj.data.name = f"{name}_Mesh"
    assign_material(obj, material)
    obj.parent = parent
    return obj


def create_gabled_roof(
    name: str,
    center: tuple[float, float, float],
    width: float,
    depth: float,
    rise: float,
    thickness: float,
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> bpy.types.Object:
    """Two roof slabs meeting at a ridge. Width along X, depth along Y."""
    root = create_root(name, parent)
    cx, cy, cz = center
    # Left slope (-X) and right slope (+X).
    slope_len = math.hypot(width * 0.5, rise)
    pitch = math.atan2(rise, width * 0.5)
    for side, sign in (("Left", -1.0), ("Right", 1.0)):
        mid_x = cx + sign * (width * 0.25)
        mid_z = cz + rise * 0.5
        slab_name = f"{name}_{side}Slab"
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mid_x, cy, mid_z))
        slab = bpy.context.object
        slab.name = slab_name
        if slab.data is not None:
            slab.data.name = f"{slab_name}_Mesh"
        slab.dimensions = (slope_len, depth + 0.12, thickness)
        slab.rotation_euler = (0.0, sign * pitch, 0.0)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        assign_material(slab, material)
        slab.parent = root
    # Thin ridge cap.
    create_box(
        f"{name}_Ridge",
        (cx, cy, cz + rise + thickness * 0.35),
        (0.08, depth + 0.18, 0.06),
        material,
        parent=root,
    )
    return root


def build_scene() -> None:
    clean_scene()

    materials = {
        "water_top": make_material("MAT_Water_Top", (0.27, 0.42, 0.55, 1.0)),
        "water_side": make_material("MAT_Water_Side", (0.90, 0.89, 0.86, 1.0)),
        "wood": make_material("MAT_Wood_Deck", (0.78, 0.73, 0.62, 1.0)),
        "wood_dark": make_material("MAT_Wood_Dark", (0.62, 0.57, 0.48, 1.0)),
        "wall": make_material("MAT_Cabin_Wall", (0.88, 0.86, 0.80, 1.0)),
        "roof": make_material("MAT_Roof_Slate", (0.36, 0.42, 0.46, 1.0)),
        "ink": make_material("MAT_Ink_Detail", (0.12, 0.14, 0.15, 1.0)),
        "door": make_material("MAT_Door_Warm", (0.55, 0.45, 0.32, 1.0)),
        "plant": make_material("MAT_Plant_Green", (0.35, 0.46, 0.38, 1.0)),
        "pot": make_material("MAT_Pot_Terracotta", (0.62, 0.42, 0.30, 1.0)),
        "buoy_red": make_material("MAT_Buoy_Red", (0.72, 0.28, 0.26, 1.0)),
        "buoy_white": make_material("MAT_Buoy_White", (0.92, 0.90, 0.86, 1.0)),
        "chimney": make_material("MAT_Chimney_Stone", (0.42, 0.44, 0.45, 1.0)),
    }

    scene_root = create_root("INK_FLOATING_HOUSE_V1")
    raft_root = create_root("GROUP_Raft", scene_root)
    cabin_root = create_root("GROUP_Cabin", scene_root)
    porch_root = create_root("GROUP_Porch", scene_root)
    prop_root = create_root("GROUP_Props", scene_root)

    # Raft sits just above the Godot ocean plane (Y ≈ -0.68). No water cube —
    # the infinite paper ocean and animated shoreline waves handle the water.
    raft_z = 0.08
    plank_count = 11
    plank_len = 6.2
    plank_width = 0.48
    plank_gap = 0.06
    total_span = plank_count * plank_width + (plank_count - 1) * plank_gap
    start_y = -total_span * 0.5 + plank_width * 0.5
    for index in range(plank_count):
        y = start_y + index * (plank_width + plank_gap)
        mat = materials["wood"] if index % 3 else materials["wood_dark"]
        create_box(
            f"WOOD_RaftPlank_{index + 1:02d}",
            (0.05, y, raft_z),
            (plank_len, plank_width, 0.16),
            mat,
            parent=raft_root,
        )

    # Edge beams.
    create_box(
        "WOOD_RaftBeam_Front",
        (0.05, -total_span * 0.5 - 0.12, raft_z + 0.02),
        (plank_len + 0.2, 0.18, 0.22),
        materials["wood_dark"],
        parent=raft_root,
    )
    create_box(
        "WOOD_RaftBeam_Back",
        (0.05, total_span * 0.5 + 0.12, raft_z + 0.02),
        (plank_len + 0.2, 0.18, 0.22),
        materials["wood_dark"],
        parent=raft_root,
    )

    # Corner fenders / bollards.
    for index, (x, y) in enumerate(
        [
            (-2.9, -2.85),
            (2.95, -2.85),
            (-2.9, 2.85),
            (3.0, 2.85),
            (3.05, -0.2),
        ],
        start=1,
    ):
        create_cylinder(
            f"WOOD_Fender_{index:02d}",
            (x, y, raft_z + 0.22),
            0.12,
            0.28,
            materials["wood_dark"],
            vertices=8,
            parent=raft_root,
        )

    # Cabin body.
    cabin_w, cabin_d, cabin_h = 3.35, 2.85, 2.35
    cabin_x, cabin_y = -0.55, -0.15
    wall_z = raft_z + 0.12 + cabin_h * 0.5
    create_box(
        "WALL_CabinBody",
        (cabin_x, cabin_y, wall_z),
        (cabin_w, cabin_d, cabin_h),
        materials["wall"],
        parent=cabin_root,
    )

    # Vertical siding suggestion: thin ink ribs on the front facade.
    for index in range(7):
        x = cabin_x - cabin_w * 0.42 + index * (cabin_w * 0.14)
        create_box(
            f"INK_WallRib_{index + 1:02d}",
            (x, cabin_y - cabin_d * 0.505, wall_z),
            (0.03, 0.02, cabin_h * 0.92),
            materials["ink"],
            parent=cabin_root,
        )

    # Door on front-right of cabin — warm panel with a thin ink outline only.
    create_box(
        "DOOR_FrontPanel",
        (cabin_x + 0.85, cabin_y - cabin_d * 0.515, raft_z + 0.12 + 1.05),
        (0.78, 0.07, 1.9),
        materials["door"],
        parent=cabin_root,
    )
    create_box(
        "INK_DoorFrameTop",
        (cabin_x + 0.85, cabin_y - cabin_d * 0.55, raft_z + 0.12 + 2.02),
        (0.88, 0.03, 0.06),
        materials["ink"],
        parent=cabin_root,
    )
    create_box(
        "INK_DoorFrameLeft",
        (cabin_x + 0.45, cabin_y - cabin_d * 0.55, raft_z + 0.12 + 1.05),
        (0.06, 0.03, 1.95),
        materials["ink"],
        parent=cabin_root,
    )
    create_box(
        "INK_DoorFrameRight",
        (cabin_x + 1.25, cabin_y - cabin_d * 0.55, raft_z + 0.12 + 1.05),
        (0.06, 0.03, 1.95),
        materials["ink"],
        parent=cabin_root,
    )

    # Four-pane window on front-left — pale glass fill, ink frame, wood mullions.
    win_x = cabin_x - 0.95
    win_y = cabin_y - cabin_d * 0.52
    win_z = raft_z + 0.12 + 1.45
    create_box(
        "GLASS_WindowPane",
        (win_x, win_y, win_z),
        (0.7, 0.04, 0.7),
        materials["ink"],
        parent=cabin_root,
    )
    create_box(
        "FRAME_WindowOuter",
        (win_x, win_y - 0.03, win_z),
        (0.82, 0.035, 0.82),
        materials["ink"],
        parent=cabin_root,
    )
    create_box(
        "WOOD_WindowMullionH",
        (win_x, win_y - 0.05, win_z),
        (0.7, 0.03, 0.05),
        materials["wood"],
        parent=cabin_root,
    )
    create_box(
        "WOOD_WindowMullionV",
        (win_x, win_y - 0.05, win_z),
        (0.05, 0.03, 0.7),
        materials["wood"],
        parent=cabin_root,
    )

    # Gabled roof.
    roof_base_z = raft_z + 0.12 + cabin_h
    roof_width = cabin_w + 0.45
    roof_rise = 1.15
    create_gabled_roof(
        "ROOF_MainGable",
        (cabin_x, cabin_y, roof_base_z),
        roof_width,
        cabin_d + 0.35,
        roof_rise,
        0.12,
        materials["roof"],
        cabin_root,
    )

    # Chimney sits on the left roof slope, not floating above the ridge.
    chimney_x = cabin_x - roof_width * 0.22
    chimney_local_t = 0.55
    chimney_z = roof_base_z + roof_rise * chimney_local_t + 0.45
    create_cylinder(
        "CHIMNEY_Stack",
        (chimney_x, cabin_y + 0.25, chimney_z),
        0.14,
        0.72,
        materials["chimney"],
        vertices=8,
        parent=cabin_root,
    )
    create_box(
        "CHIMNEY_Cap",
        (chimney_x, cabin_y + 0.25, chimney_z + 0.4),
        (0.38, 0.38, 0.07),
        materials["chimney"],
        parent=cabin_root,
    )

    # Porch / pergola on the right (+X).
    porch_x = cabin_x + cabin_w * 0.5 + 1.05
    porch_deck_z = raft_z + 0.14
    create_box(
        "WOOD_PorchDeck",
        (porch_x, cabin_y, porch_deck_z),
        (1.85, 2.55, 0.12),
        materials["wood"],
        parent=porch_root,
    )
    post_positions = [
        (porch_x - 0.7, cabin_y - 1.05),
        (porch_x + 0.7, cabin_y - 1.05),
        (porch_x - 0.7, cabin_y + 1.05),
        (porch_x + 0.7, cabin_y + 1.05),
    ]
    for index, (px, py) in enumerate(post_positions, start=1):
        create_cylinder(
            f"WOOD_PorchPost_{index:02d}",
            (px, py, porch_deck_z + 1.15),
            0.07,
            2.2,
            materials["wood_dark"],
            vertices=8,
            parent=porch_root,
        )
    # Slatted porch roof.
    for index in range(8):
        y = cabin_y - 1.15 + index * 0.33
        create_box(
            f"WOOD_PorchSlat_{index + 1:02d}",
            (porch_x, y, porch_deck_z + 2.28),
            (1.95, 0.16, 0.07),
            materials["wood"],
            parent=porch_root,
        )
    create_box(
        "WOOD_PorchBeam_Front",
        (porch_x, cabin_y - 1.2, porch_deck_z + 2.2),
        (1.95, 0.12, 0.12),
        materials["wood_dark"],
        parent=porch_root,
    )
    create_box(
        "WOOD_PorchBeam_Back",
        (porch_x, cabin_y + 1.2, porch_deck_z + 2.2),
        (1.95, 0.12, 0.12),
        materials["wood_dark"],
        parent=porch_root,
    )

    # Ladder into the water on the front-right corner, clearly readable in the default view.
    ladder_x = 2.55
    ladder_y = -2.95
    for index, z in enumerate(
        [raft_z - 0.15, raft_z - 0.55, raft_z - 0.95, raft_z - 1.35, raft_z - 1.75],
        start=1,
    ):
        create_box(
            f"WOOD_LadderRung_{index:02d}",
            (ladder_x, ladder_y, z),
            (0.55, 0.08, 0.06),
            materials["wood"],
            parent=prop_root,
        )
    create_cylinder(
        "WOOD_LadderRail_L",
        (ladder_x - 0.28, ladder_y, raft_z - 0.85),
        0.045,
        2.0,
        materials["wood_dark"],
        vertices=8,
        parent=prop_root,
    )
    create_cylinder(
        "WOOD_LadderRail_R",
        (ladder_x + 0.28, ladder_y, raft_z - 0.85),
        0.045,
        2.0,
        materials["wood_dark"],
        vertices=8,
        parent=prop_root,
    )

    # Lifebuoy on front wall.
    buoy_loc = (cabin_x - 0.15, cabin_y - cabin_d * 0.55, raft_z + 1.55)
    create_torus(
        "BUOY_RingRed",
        buoy_loc,
        0.28,
        0.07,
        materials["buoy_red"],
        parent=prop_root,
    )
    create_box(
        "BUOY_StripeWhite_A",
        (buoy_loc[0], buoy_loc[1] - 0.02, buoy_loc[2] + 0.22),
        (0.18, 0.08, 0.1),
        materials["buoy_white"],
        parent=prop_root,
    )
    create_box(
        "BUOY_StripeWhite_B",
        (buoy_loc[0], buoy_loc[1] - 0.02, buoy_loc[2] - 0.22),
        (0.18, 0.08, 0.1),
        materials["buoy_white"],
        parent=prop_root,
    )

    # Simple chair under the porch.
    chair_x, chair_y = porch_x + 0.15, cabin_y - 0.35
    create_box(
        "WOOD_ChairSeat",
        (chair_x, chair_y, porch_deck_z + 0.42),
        (0.55, 0.55, 0.08),
        materials["wood"],
        parent=prop_root,
    )
    create_box(
        "WOOD_ChairBack",
        (chair_x - 0.22, chair_y, porch_deck_z + 0.85),
        (0.08, 0.55, 0.7),
        materials["wood_dark"],
        parent=prop_root,
    )
    for index, (ox, oy) in enumerate(
        [(-0.2, -0.2), (0.2, -0.2), (-0.2, 0.2), (0.2, 0.2)],
        start=1,
    ):
        create_cylinder(
            f"WOOD_ChairLeg_{index:02d}",
            (chair_x + ox, chair_y + oy, porch_deck_z + 0.2),
            0.04,
            0.4,
            materials["wood_dark"],
            vertices=6,
            parent=prop_root,
        )

    # Potted plant near the front-left corner of the cabin, clearly visible.
    pot_x, pot_y = cabin_x - 0.55, cabin_y - cabin_d * 0.78
    create_cylinder(
        "POT_Planter",
        (pot_x, pot_y, raft_z + 0.28),
        0.16,
        0.24,
        materials["pot"],
        vertices=8,
        parent=prop_root,
    )
    bpy.ops.mesh.primitive_cone_add(
        vertices=7,
        radius1=0.28,
        radius2=0.02,
        depth=0.55,
        location=(pot_x, pot_y, raft_z + 0.62),
    )
    foliage = bpy.context.object
    foliage.name = "PLANT_FoliageCone"
    if foliage.data is not None:
        foliage.data.name = "PLANT_FoliageCone_Mesh"
    assign_material(foliage, materials["plant"])
    foliage.parent = prop_root
    create_box(
        "PLANT_LeafAccent",
        (pot_x + 0.12, pot_y - 0.08, raft_z + 0.78),
        (0.32, 0.1, 0.06),
        materials["plant"],
        rotation_z=0.55,
        parent=prop_root,
    )


def parse_output_path() -> Path:
    args = sys.argv
    if "--" in args:
        script_args = args[args.index("--") + 1 :]
    else:
        script_args = []
    if script_args:
        return Path(script_args[0]).expanduser().resolve()
    return DEFAULT_OUTPUT


def report_bounds() -> None:
    mesh_objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    points: list[Vector] = []
    for obj in mesh_objects:
        points.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
    minimum = Vector(
        (min(p.x for p in points), min(p.y for p in points), min(p.z for p in points))
    )
    maximum = Vector(
        (max(p.x for p in points), max(p.y for p in points), max(p.z for p in points))
    )
    size = maximum - minimum
    print(
        "MODEL_BOUNDS_BLENDER_Z_UP "
        f"min=({minimum.x:.3f}, {minimum.y:.3f}, {minimum.z:.3f}) "
        f"max=({maximum.x:.3f}, {maximum.y:.3f}, {maximum.z:.3f}) "
        f"size=({size.x:.3f}, {size.y:.3f}, {size.z:.3f})"
    )
    print(f"MODEL_OBJECT_COUNT {len(mesh_objects)}")


def main() -> None:
    build_scene()
    output_path = parse_output_path()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report_bounds()
    bpy.ops.export_scene.gltf(
        filepath=str(output_path),
        export_format="GLB",
        use_selection=False,
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
    )
    print(f"MODEL_EXPORTED {output_path}")


if __name__ == "__main__":
    main()

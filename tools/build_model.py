"""Build the custom low-poly lighthouse used by the Godot ink-look V2 demo.

The model deliberately contains no textures.  Semantic object and material names
allow the Godot scene to replace colors or shaders without depending on Blender.

Blender coordinates:
    +Z = up
    -Y = the visual front of the lighthouse / the direction of the stairs

The glTF exporter converts this to the normal Y-up glTF/Godot convention.
"""

from __future__ import annotations

import math
import os
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parent.parent
DEFAULT_OUTPUT = PROJECT_ROOT / "assets" / "lighthouse_v2.glb"
sys.path.insert(0, str(SCRIPT_PATH.parent))

from island_geometry import ISLAND_POINTS_BLENDER, RNG_SEED


RNG = random.Random(RNG_SEED)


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
    roughness: float = 0.86,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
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
    bsdf.inputs["Alpha"].default_value = color[3]
    if emission_color is not None:
        emission_input = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
        if emission_input is not None:
            emission_input.default_value = emission_color
        strength_input = bsdf.inputs.get("Emission Strength")
        if strength_input is not None:
            strength_input.default_value = emission_strength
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


def create_mesh(
    name: str,
    vertices: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    material: bpy.types.Material,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    assign_material(obj, material)
    obj.parent = parent
    return obj


def create_irregular_prism(
    name: str,
    points: list[tuple[float, float]],
    bottom_z: float,
    top_z: float,
    material: bpy.types.Material,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    count = len(points)
    vertices = [(x, y, bottom_z) for x, y in points]
    vertices += [(x, y, top_z) for x, y in points]

    # Reverse the bottom face so its normal points down.
    faces: list[tuple[int, ...]] = [tuple(reversed(range(count)))]
    faces.append(tuple(range(count, count * 2)))
    for i in range(count):
        j = (i + 1) % count
        faces.append((i, j, count + j, count + i))
    return create_mesh(name, vertices, faces, material, parent)


def create_box(
    name: str,
    location: tuple[float, float, float],
    dimensions: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    rotation_z: float = 0.0,
    parent: bpy.types.Object | None = None,
    bevel: float = 0.0,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=(0.0, 0.0, rotation_z))
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign_material(obj, material)
    obj.parent = parent
    if bevel > 0.0:
        modifier = obj.modifiers.new("Tiny_Edge_Soften", "BEVEL")
        modifier.width = bevel
        modifier.segments = 1
    return obj


def create_cylinder(
    name: str,
    location: tuple[float, float, float],
    radius: float,
    depth: float,
    material: bpy.types.Material,
    *,
    vertices: int = 8,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        end_fill_type="NGON",
        location=location,
    )
    obj = bpy.context.object
    obj.name = name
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
    major_segments: int = 16,
    minor_segments: int = 4,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_radius,
        minor_radius=minor_radius,
        major_segments=major_segments,
        minor_segments=minor_segments,
        location=location,
    )
    obj = bpy.context.object
    obj.name = name
    assign_material(obj, material)
    obj.parent = parent
    return obj


def create_rock(
    name: str,
    location: tuple[float, float, float],
    scale: tuple[float, float, float],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    rotation_z: float,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = (
        RNG.uniform(-0.22, 0.22),
        RNG.uniform(-0.22, 0.22),
        rotation_z,
    )
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign_material(obj, material)
    obj.parent = parent
    return obj


def create_grass_tuft(
    name: str,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    blades: int = 7,
    height: float = 0.42,
) -> bpy.types.Object:
    root = create_root(name, parent)
    root.location = location
    for index in range(blades):
        angle = (index / blades) * math.tau + RNG.uniform(-0.28, 0.28)
        radius = RNG.uniform(0.02, 0.12)
        blade_height = height * RNG.uniform(0.64, 1.08)
        x = math.cos(angle) * radius
        y = math.sin(angle) * radius
        bpy.ops.mesh.primitive_cone_add(
            vertices=3,
            radius1=0.030,
            radius2=0.003,
            depth=blade_height,
            location=(x, y, blade_height * 0.5),
            rotation=(RNG.uniform(-0.18, 0.18), RNG.uniform(-0.18, 0.18), angle),
        )
        blade = bpy.context.object
        blade.name = f"{name}_Blade_{index + 1:02d}"
        assign_material(blade, material)
        blade.parent = root
    return root


def create_ink_segment(
    name: str,
    start: tuple[float, float],
    end: tuple[float, float],
    z: float,
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    width: float = 0.018,
) -> bpy.types.Object:
    start_v = Vector(start)
    end_v = Vector(end)
    delta = end_v - start_v
    center = (start_v + end_v) * 0.5
    return create_box(
        name,
        (center.x, center.y, z),
        (delta.length, width, 0.012),
        material,
        rotation_z=math.atan2(delta.y, delta.x),
        parent=parent,
    )


def build_scene() -> dict[str, bpy.types.Material]:
    clean_scene()

    # These colors are intentionally restrained. Godot will perform the final
    # blue/cream grade, but neutral source colors make look-development easier.
    materials = {
        "island": make_material("MAT_Island_WarmStone", (0.56, 0.53, 0.45, 1.0)),
        "island_side": make_material("MAT_Island_SideStone", (0.42, 0.43, 0.40, 1.0)),
        "rock_a": make_material("MAT_Rock_Mid", (0.43, 0.43, 0.39, 1.0)),
        "rock_b": make_material("MAT_Rock_Light", (0.53, 0.51, 0.45, 1.0)),
        "tower": make_material("MAT_Tower_Cream", (0.77, 0.72, 0.61, 1.0)),
        "tower_side": make_material("MAT_Tower_ShadowCream", (0.68, 0.65, 0.57, 1.0)),
        "stair": make_material("MAT_Stair_Limestone", (0.65, 0.61, 0.52, 1.0)),
        "ink": make_material("MAT_Ink_BlueBlack", (0.055, 0.085, 0.095, 1.0)),
        "window": make_material("MAT_Window_DeepBlue", (0.060, 0.095, 0.105, 1.0)),
        "metal": make_material("MAT_Lantern_DarkMetal", (0.075, 0.105, 0.110, 1.0), metallic=0.18),
        "glass": make_material("MAT_Lantern_PaleGlass", (0.50, 0.58, 0.57, 0.42), roughness=0.28),
        "light": make_material(
            "MAT_Lantern_WarmLight",
            (0.94, 0.70, 0.27, 1.0),
            emission_color=(1.0, 0.56, 0.16, 1.0),
            emission_strength=2.2,
            roughness=0.4,
        ),
        "grass": make_material("MAT_DryGrass_BlueGray", (0.18, 0.26, 0.26, 1.0)),
    }

    scene_root = create_root("INK_LIGHTHOUSE_V2")
    island_root = create_root("GROUP_Island", scene_root)
    tower_root = create_root("GROUP_Lighthouse", scene_root)
    stair_root = create_root("GROUP_Stairway", scene_root)
    detail_root = create_root("GROUP_IllustrationDetails", scene_root)

    # Alternating insets and projections keep the island from reading as a
    # manufactured oval.  The uneven cliff silhouette is visible even after
    # the 2x render is reduced to the final page size.
    island_points = list(ISLAND_POINTS_BLENDER)
    island = create_irregular_prism(
        "ISLAND_MainSlab",
        island_points,
        -0.68,
        0.14,
        materials["island_side"],
        island_root,
    )

    # A second paper-thin top polygon gives Godot an independent top-surface
    # material without complicating the rock slab's side topology.
    top_points = [(x * 0.988, y * 0.988) for x, y in island_points]
    create_irregular_prism(
        "ISLAND_TopSurface",
        top_points,
        0.125,
        0.165,
        materials["island"],
        island_root,
    )

    mound_points = [
        (-2.18, -0.36),
        (-1.68, -1.28),
        (-0.48, -1.64),
        (0.72, -1.44),
        (1.78, -0.58),
        (2.15, 0.42),
        (1.68, 1.48),
        (0.62, 2.01),
        (-0.72, 1.94),
        (-1.80, 1.18),
    ]
    mound_points = [(x, y + 0.48) for x, y in mound_points]
    create_irregular_prism(
        "ISLAND_LighthouseShelf",
        mound_points,
        0.15,
        0.48,
        materials["rock_b"],
        island_root,
    )

    # The reference has a calm, tall tapered masonry shaft. A square frustum
    # produces two large readable planes in an isometric camera.
    tower_center_y = 0.64
    tower_bottom_z = 0.67
    tower_top_z = 7.08
    bottom_half = 0.91
    top_half = 0.64
    tower_vertices = [
        (-bottom_half, tower_center_y - bottom_half, tower_bottom_z),
        (bottom_half, tower_center_y - bottom_half, tower_bottom_z),
        (bottom_half, tower_center_y + bottom_half, tower_bottom_z),
        (-bottom_half, tower_center_y + bottom_half, tower_bottom_z),
        (-top_half, tower_center_y - top_half, tower_top_z),
        (top_half, tower_center_y - top_half, tower_top_z),
        (top_half, tower_center_y + top_half, tower_top_z),
        (-top_half, tower_center_y + top_half, tower_top_z),
    ]
    tower_faces = [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    ]
    tower = create_mesh("TOWER_TaperedMasonryBody", tower_vertices, tower_faces, materials["tower"], tower_root)
    # Assign the right/back faces a subtly darker source material. This preserves
    # gentle architectural plane separation even before the Godot shader.
    tower.data.materials.append(materials["tower_side"])
    for polygon in tower.data.polygons:
        if polygon.index in (3, 4):
            polygon.material_index = 1

    create_cylinder(
        "TOWER_BasePlinth",
        (0.0, tower_center_y, 0.59),
        1.23,
        0.28,
        materials["tower_side"],
        vertices=8,
        parent=tower_root,
    )
    create_cylinder(
        "TOWER_BaseCap",
        (0.0, tower_center_y, 0.77),
        1.04,
        0.16,
        materials["tower"],
        vertices=8,
        parent=tower_root,
    )

    def shaft_half_width(z: float) -> float:
        t = (z - tower_bottom_z) / (tower_top_z - tower_bottom_z)
        return bottom_half + (top_half - bottom_half) * t

    # Front openings are sparse on purpose: the wall surface stays quiet, as in
    # the user's reference illustration.
    for index, (z, x_offset) in enumerate(((2.08, -0.18), (4.18, 0.18), (5.72, -0.10)), start=1):
        half = shaft_half_width(z)
        create_box(
            f"TOWER_Window_Front_{index:02d}",
            (x_offset, tower_center_y - half - 0.018, z),
            (0.25, 0.038, 0.54),
            materials["window"],
            parent=tower_root,
        )

    side_z = 3.18
    side_half = shaft_half_width(side_z)
    create_box(
        "TOWER_Window_Right_01",
        (side_half + 0.018, tower_center_y + 0.14, side_z),
        (0.038, 0.28, 0.57),
        materials["window"],
        parent=tower_root,
    )
    create_box(
        "TOWER_Door_Front",
        (0.23, tower_center_y - bottom_half - 0.022, 1.17),
        (0.44, 0.045, 0.94),
        materials["window"],
        parent=tower_root,
    )
    # Tiny lintel and threshold make the door read in silhouette without adding
    # decorative noise.
    create_box(
        "TOWER_Door_Lintel",
        (0.23, tower_center_y - bottom_half - 0.043, 1.66),
        (0.51, 0.055, 0.075),
        materials["ink"],
        parent=tower_root,
    )
    create_box(
        "TOWER_Door_Threshold",
        (0.23, tower_center_y - bottom_half - 0.12, 0.70),
        (0.56, 0.24, 0.10),
        materials["tower_side"],
        parent=tower_root,
    )

    # Balcony deck, open lamp cage and two restrained railing rings.
    create_cylinder(
        "LANTERN_BalconyStoneDeck",
        (0.0, tower_center_y, 7.14),
        1.12,
        0.20,
        materials["tower_side"],
        vertices=12,
        parent=tower_root,
    )
    create_cylinder(
        "LANTERN_CageFloor",
        (0.0, tower_center_y, 7.31),
        0.67,
        0.15,
        materials["metal"],
        vertices=12,
        parent=tower_root,
    )

    railing_radius = 0.96
    for index in range(12):
        angle = index * math.tau / 12.0
        create_cylinder(
            f"LANTERN_RailPost_{index + 1:02d}",
            (
                math.cos(angle) * railing_radius,
                tower_center_y + math.sin(angle) * railing_radius,
                7.65,
            ),
            0.026,
            0.70,
            materials["metal"],
            vertices=6,
            parent=tower_root,
        )
    create_torus(
        "LANTERN_Rail_LowerRing",
        (0.0, tower_center_y, 7.49),
        railing_radius,
        0.024,
        materials["metal"],
        parent=tower_root,
    )
    create_torus(
        "LANTERN_Rail_UpperRing",
        (0.0, tower_center_y, 7.98),
        railing_radius,
        0.030,
        materials["metal"],
        parent=tower_root,
    )

    # Glass is one calm faceted volume; dark posts remain legible after the ink
    # post-process and avoid the busy "bird cage" appearance of the old asset.
    create_cylinder(
        "LANTERN_PaleGlassCage",
        (0.0, tower_center_y, 8.08),
        0.56,
        1.42,
        materials["glass"],
        vertices=8,
        parent=tower_root,
    )
    for index in range(8):
        angle = index * math.tau / 8.0 + math.pi / 8.0
        create_cylinder(
            f"LANTERN_CagePost_{index + 1:02d}",
            (
                math.cos(angle) * 0.565,
                tower_center_y + math.sin(angle) * 0.565,
                8.08,
            ),
            0.025,
            1.45,
            materials["metal"],
            vertices=6,
            parent=tower_root,
        )
    create_torus(
        "LANTERN_CageBottomRing",
        (0.0, tower_center_y, 7.40),
        0.565,
        0.032,
        materials["metal"],
        parent=tower_root,
    )
    create_torus(
        "LANTERN_CageTopRing",
        (0.0, tower_center_y, 8.77),
        0.565,
        0.032,
        materials["metal"],
        parent=tower_root,
    )
    create_cylinder(
        "LANTERN_WarmLightCore",
        (0.0, tower_center_y, 8.05),
        0.24,
        0.70,
        materials["light"],
        vertices=8,
        parent=tower_root,
    )
    bpy.ops.mesh.primitive_cone_add(
        vertices=12,
        radius1=0.82,
        radius2=0.10,
        depth=0.58,
        location=(0.0, tower_center_y, 9.05),
    )
    roof = bpy.context.object
    roof.name = "LANTERN_HippedMetalRoof"
    assign_material(roof, materials["metal"])
    roof.parent = tower_root
    create_cylinder(
        "LANTERN_RoofFinialStem",
        (0.0, tower_center_y, 9.48),
        0.025,
        0.46,
        materials["metal"],
        vertices=6,
        parent=tower_root,
    )
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=1,
        radius=0.105,
        location=(0.0, tower_center_y, 9.69),
    )
    finial = bpy.context.object
    finial.name = "LANTERN_RoofFinialOrb"
    assign_material(finial, materials["metal"])
    finial.parent = tower_root

    # Curved stair: a shallow S leads from the door to the front edge. Each step
    # is a separate mesh, giving the outline pass crisp, hand-built rhythm.
    step_count = 18
    path: list[tuple[float, float]] = []
    for index in range(step_count):
        t = index / (step_count - 1)
        x = 0.23 + 0.72 * math.sin(math.pi * t) - 0.08 * t
        y = -0.38 - 4.12 * t
        path.append((x, y))

    for index, (x, y) in enumerate(path):
        if index == 0:
            tangent = Vector(path[1]) - Vector(path[0])
        elif index == step_count - 1:
            tangent = Vector(path[-1]) - Vector(path[-2])
        else:
            tangent = Vector(path[index + 1]) - Vector(path[index - 1])
        rotation_z = math.atan2(tangent.y, tangent.x) - math.pi / 2.0
        t = index / (step_count - 1)
        top_z = 0.76 + (0.24 - 0.76) * t
        box_height = max(0.08, top_z - 0.15)
        create_box(
            f"STAIR_Step_{index + 1:02d}",
            (x, y, 0.15 + box_height * 0.5),
            (0.86, 0.31, box_height),
            materials["stair"],
            rotation_z=rotation_z,
            parent=stair_root,
        )

    rock_specs = [
        # A higher, asymmetrical ring partly buries the lighthouse plinth. This
        # shortens the exposed shaft visually and matches the rocky reference
        # much better than a clean tower planted on a flat disc.
        ((-1.72, 0.34, 0.84), (0.94, 0.72, 0.82)),
        ((1.68, 0.80, 0.83), (0.88, 0.66, 0.78)),
        ((-1.10, 1.82, 0.82), (0.82, 0.65, 0.76)),
        ((1.10, 1.88, 0.86), (0.88, 0.76, 0.78)),
        ((-1.90, -0.61, 0.75), (0.78, 0.66, 0.66)),
        ((1.78, -0.65, 0.80), (0.85, 0.62, 0.72)),
        ((-0.72, 2.34, 0.73), (0.67, 0.53, 0.61)),
        ((2.18, 0.12, 0.72), (0.72, 0.58, 0.64)),
        ((-2.26, 1.26, 0.67), (0.69, 0.52, 0.55)),
        ((0.42, 2.52, 0.66), (0.62, 0.49, 0.56)),
        ((-3.55, -2.12, 0.38), (0.52, 0.36, 0.38)),
        ((3.78, -1.54, 0.39), (0.49, 0.40, 0.42)),
        ((-3.75, 1.40, 0.39), (0.62, 0.42, 0.40)),
        ((2.92, 2.12, 0.39), (0.58, 0.44, 0.41)),
        ((-2.58, -3.15, 0.36), (0.43, 0.33, 0.33)),
        ((2.64, -3.20, 0.36), (0.50, 0.32, 0.34)),
    ]
    for index, (location, scale) in enumerate(rock_specs, start=1):
        create_rock(
            f"ROCK_Boulder_{index:02d}",
            location,
            scale,
            materials["rock_a" if index % 2 else "rock_b"],
            detail_root,
            rotation_z=RNG.uniform(0.0, math.tau),
        )

    grass_specs = [
        ("DETAIL_GrassTuft_FrontLeft", (-2.17, -2.42, 0.18), 0.66),
        ("DETAIL_GrassTuft_FrontRight", (2.65, -2.40, 0.18), 0.37),
        ("DETAIL_GrassTuft_Back", (-2.45, 1.92, 0.18), 0.34),
    ]
    for name, location, height in grass_specs:
        create_grass_tuft(name, location, materials["grass"], detail_root, height=height)

    crack_lines = [
        ((-4.10, -1.12), (-3.45, -1.01)),
        ((-3.45, -1.01), (-3.13, -0.70)),
        ((3.20, -2.58), (3.78, -2.32)),
        ((3.78, -2.32), (4.02, -1.94)),
        ((-1.45, -3.31), (-0.92, -3.15)),
        ((-0.92, -3.15), (-0.62, -2.86)),
        ((2.38, 2.56), (2.73, 2.27)),
        ((-3.13, 2.05), (-2.66, 1.90)),
    ]
    for index, (start, end) in enumerate(crack_lines, start=1):
        create_ink_segment(
            f"DETAIL_InkCrack_{index:02d}",
            start,
            end,
            0.191,
            materials["ink"],
            detail_root,
        )

    # A handful of flat stone shards make the island perimeter feel eroded,
    # without turning it into a generic game-rock cluster.
    shard_specs = [
        ((-4.55, -0.12, 0.23), (0.32, 0.18, 0.12), 0.38),
        ((4.15, 0.70, 0.22), (0.36, 0.22, 0.10), -0.25),
        ((0.26, -3.73, 0.22), (0.29, 0.17, 0.09), 0.72),
        ((-1.05, 2.83, 0.23), (0.31, 0.18, 0.10), -0.48),
    ]
    for index, (location, dims, rotation) in enumerate(shard_specs, start=1):
        create_box(
            f"ROCK_FlatShard_{index:02d}",
            location,
            dims,
            materials["rock_b"],
            rotation_z=rotation,
            parent=detail_root,
        )

    return materials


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
    minimum = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    maximum = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    size = maximum - minimum
    print(
        "MODEL_BOUNDS_BLENDER_Z_UP "
        f"min=({minimum.x:.3f}, {minimum.y:.3f}, {minimum.z:.3f}) "
        f"max=({maximum.x:.3f}, {maximum.y:.3f}, {maximum.z:.3f}) "
        f"size=({size.x:.3f}, {size.y:.3f}, {size.z:.3f})"
    )
    print("MODEL_ORIENTATION Blender +Z up; lighthouse/stair front points toward -Y.")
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

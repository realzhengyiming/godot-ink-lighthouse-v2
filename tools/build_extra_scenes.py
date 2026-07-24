"""Build four compact relaxing ink dioramas as separate GLB files.

Scenes:
  1. cliff teahouse
  2. windmill island
  3. onsen pavilion
  4. balloon camp
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SCRIPT_PATH = Path(__file__).resolve()
PROJECT_ROOT = SCRIPT_PATH.parent.parent
sys.path.insert(0, str(SCRIPT_PATH.parent))

from extra_scene_geometry import SCENE_ISLANDS_BLENDER


def clean_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        if block.users == 0:
            bpy.data.meshes.remove(block)


def make_material(name: str, color: tuple[float, float, float, float]) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    bsdf = next(
        (n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"),
        None,
    )
    if bsdf is None:
        bsdf = material.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = 0.9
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


def name_data(obj: bpy.types.Object, name: str) -> None:
    obj.name = name
    if obj.data is not None:
        obj.data.name = f"{name}_Mesh"


def create_box(
    name: str,
    location: tuple[float, float, float],
    dimensions: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    rotation_z: float = 0.0,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=(0.0, 0.0, rotation_z))
    obj = bpy.context.object
    name_data(obj, name)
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
    name_data(obj, name)
    assign_material(obj, material)
    obj.parent = parent
    return obj


def create_cone(
    name: str,
    location: tuple[float, float, float],
    radius1: float,
    depth: float,
    material: bpy.types.Material,
    *,
    vertices: int = 8,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cone_add(
        vertices=vertices,
        radius1=radius1,
        radius2=0.02,
        depth=depth,
        location=location,
    )
    obj = bpy.context.object
    name_data(obj, name)
    assign_material(obj, material)
    obj.parent = parent
    return obj


def create_icosphere(
    name: str,
    location: tuple[float, float, float],
    radius: float,
    material: bpy.types.Material,
    *,
    subdivisions: int = 1,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=subdivisions,
        radius=radius,
        location=location,
    )
    obj = bpy.context.object
    name_data(obj, name)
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
    faces: list[tuple[int, ...]] = [tuple(reversed(range(count)))]
    faces.append(tuple(range(count, count * 2)))
    for i in range(count):
        j = (i + 1) % count
        faces.append((i, j, count + j, count + i))
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    assign_material(obj, material)
    obj.parent = parent
    return obj


def create_gabled_roof(
    name: str,
    center: tuple[float, float, float],
    width: float,
    depth: float,
    rise: float,
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> None:
    cx, cy, cz = center
    slope_len = math.hypot(width * 0.5, rise)
    pitch = math.atan2(rise, width * 0.5)
    for side, sign in (("Left", -1.0), ("Right", 1.0)):
        mid_x = cx + sign * (width * 0.25)
        mid_z = cz + rise * 0.5
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(mid_x, cy, mid_z))
        slab = bpy.context.object
        name_data(slab, f"{name}_{side}Slab")
        slab.dimensions = (slope_len, depth + 0.1, 0.1)
        slab.rotation_euler = (0.0, sign * pitch, 0.0)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        assign_material(slab, material)
        slab.parent = parent


def materials() -> dict[str, bpy.types.Material]:
    return {
        "island_side": make_material("MAT_IslandSide", (0.42, 0.43, 0.40, 1.0)),
        "sand": make_material("MAT_Sand", (0.72, 0.67, 0.56, 1.0)),
        "wood": make_material("MAT_Wood", (0.78, 0.73, 0.62, 1.0)),
        "wood_dark": make_material("MAT_WoodDark", (0.58, 0.52, 0.42, 1.0)),
        "wall": make_material("MAT_Wall", (0.86, 0.84, 0.78, 1.0)),
        "roof": make_material("MAT_Roof", (0.36, 0.42, 0.46, 1.0)),
        "stone": make_material("MAT_Stone", (0.48, 0.49, 0.47, 1.0)),
        "ink": make_material("MAT_Ink", (0.10, 0.12, 0.13, 1.0)),
        "plant": make_material("MAT_Plant", (0.30, 0.40, 0.34, 1.0)),
        "lamp": make_material("MAT_Lamp", (0.90, 0.74, 0.40, 1.0)),
        "water": make_material("MAT_PoolWater", (0.30, 0.48, 0.62, 1.0)),
        "balloon": make_material("MAT_Balloon", (0.78, 0.42, 0.36, 1.0)),
        "cloth": make_material("MAT_Cloth", (0.70, 0.66, 0.58, 1.0)),
    }


def add_island(
    mats: dict[str, bpy.types.Material],
    parent: bpy.types.Object,
    scene_key: str,
    top_z: float = 0.16,
) -> float:
    points = list(SCENE_ISLANDS_BLENDER[scene_key])
    create_irregular_prism(
        "ISLAND_SideCliff",
        points,
        -0.55,
        top_z,
        mats["island_side"],
        parent,
    )
    top_pts = [(x * 0.97, y * 0.97) for x, y in points]
    create_irregular_prism(
        "ISLAND_TopSand",
        top_pts,
        top_z - 0.02,
        top_z + 0.05,
        mats["sand"],
        parent,
    )
    return top_z + 0.05


def add_pine(
    mats: dict[str, bpy.types.Material],
    parent: bpy.types.Object,
    loc: tuple[float, float, float],
    scale: float,
    index: int,
) -> None:
    create_cylinder(
        f"WOOD_PineTrunk_{index:02d}",
        (loc[0], loc[1], loc[2] + 0.25 * scale),
        0.08 * scale,
        0.5 * scale,
        mats["wood_dark"],
        vertices=6,
        parent=parent,
    )
    create_cone(
        f"PLANT_PineCrown_{index:02d}",
        (loc[0], loc[1], loc[2] + 0.85 * scale),
        0.55 * scale,
        1.1 * scale,
        mats["plant"],
        vertices=7,
        parent=parent,
    )


def build_teahouse(mats: dict[str, bpy.types.Material]) -> None:
    root = create_root("SCENE_01_TEAHOUSE")
    ground = add_island(mats, root, "scene_01_teahouse", top_z=0.2)
    # Cliff rise on the back.
    create_box(
        "STONE_CliffBlock",
        (0.0, 1.6, ground + 0.7),
        (5.5, 1.8, 1.5),
        mats["stone"],
        parent=root,
    )
    create_box(
        "WOOD_DeckPlatform",
        (0.0, -0.35, ground + 0.08),
        (3.6, 2.8, 0.14),
        mats["wood"],
        parent=root,
    )
    create_box(
        "WALL_TeaHouse",
        (-0.2, -0.2, ground + 1.05),
        (2.4, 2.0, 1.8),
        mats["wall"],
        parent=root,
    )
    create_gabled_roof(
        "ROOF_TeaHouse",
        (-0.2, -0.2, ground + 1.95),
        2.8,
        2.35,
        0.95,
        mats["roof"],
        root,
    )
    create_box(
        "DOOR_Front",
        (-0.2, -1.25, ground + 0.95),
        (0.7, 0.08, 1.4),
        mats["wood_dark"],
        parent=root,
    )
    create_box(
        "FRAME_Window",
        (0.7, -1.22, ground + 1.35),
        (0.55, 0.06, 0.55),
        mats["ink"],
        parent=root,
    )
    create_cylinder(
        "STONE_Lantern",
        (1.55, -1.35, ground + 0.45),
        0.18,
        0.7,
        mats["stone"],
        vertices=8,
        parent=root,
    )
    create_box(
        "LAMP_LanternGlow",
        (1.55, -1.35, ground + 0.85),
        (0.28, 0.28, 0.22),
        mats["lamp"],
        parent=root,
    )
    add_pine(mats, root, (-2.2, 0.5, ground), 1.0, 1)
    add_pine(mats, root, (2.35, 0.2, ground), 0.78, 2)


def build_windmill(mats: dict[str, bpy.types.Material]) -> None:
    root = create_root("SCENE_02_WINDMILL")
    ground = add_island(mats, root, "scene_02_windmill", top_z=0.18)
    create_cylinder(
        "WALL_MillTower",
        (0.0, 0.2, ground + 1.7),
        0.85,
        3.3,
        mats["wall"],
        vertices=10,
        parent=root,
    )
    create_cone(
        "ROOF_MillCap",
        (0.0, 0.2, ground + 3.65),
        1.05,
        0.95,
        mats["roof"],
        vertices=8,
        parent=root,
    )
    hub = (0.0, -0.75, ground + 2.55)
    create_cylinder(
        "WOOD_BladeHub",
        hub,
        0.18,
        0.35,
        mats["wood_dark"],
        vertices=8,
        rotation=(math.pi * 0.5, 0.0, 0.0),
        parent=root,
    )
    for i, angle in enumerate((0.2, 1.0, 1.8, 2.6)):
        # Approximate four blades around the hub with simple tilted boxes.
        bx = hub[0] + math.cos(angle) * 0.2
        bz = hub[2] + math.sin(angle) * 0.2
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, hub[1] - 0.08, bz))
        blade = bpy.context.object
        name_data(blade, f"WOOD_MillBlade_{i + 1:02d}")
        blade.dimensions = (0.42, 0.08, 2.3)
        blade.rotation_euler = (0.35, -angle, 0.15)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        assign_material(blade, mats["wood"])
        blade.parent = root
    create_box(
        "WALL_MillShed",
        (2.0, 0.8, ground + 0.7),
        (1.8, 1.5, 1.2),
        mats["wall"],
        parent=root,
    )
    create_gabled_roof(
        "ROOF_MillShed",
        (2.0, 0.8, ground + 1.3),
        2.1,
        1.7,
        0.55,
        mats["roof"],
        root,
    )
    create_box(
        "DOOR_Shed",
        (2.0, 0.0, ground + 0.65),
        (0.55, 0.08, 1.0),
        mats["wood_dark"],
        parent=root,
    )
    for i, x in enumerate((-1.8, -0.6, 0.6, 1.8)):
        create_cylinder(
            f"WOOD_FencePost_{i + 1:02d}",
            (x, -2.2, ground + 0.35),
            0.07,
            0.55,
            mats["wood_dark"],
            vertices=6,
            parent=root,
        )


def build_onsen(mats: dict[str, bpy.types.Material]) -> None:
    root = create_root("SCENE_03_ONSEN")
    ground = add_island(mats, root, "scene_03_onsen", top_z=0.16)
    create_box(
        "WOOD_BathOuter",
        (0.0, 0.15, ground + 0.35),
        (3.2, 2.6, 0.55),
        mats["wood"],
        parent=root,
    )
    create_box(
        "WATER_TopSurface",
        (0.0, 0.15, ground + 0.58),
        (2.7, 2.1, 0.08),
        mats["water"],
        parent=root,
    )
    for i, (x, y) in enumerate(((-1.4, -1.2), (1.4, -1.2), (-1.4, 1.4), (1.4, 1.4))):
        create_cylinder(
            f"WOOD_PavilionPost_{i + 1:02d}",
            (x, y, ground + 1.35),
            0.09,
            2.2,
            mats["wood_dark"],
            vertices=8,
            parent=root,
        )
    for i in range(7):
        create_box(
            f"WOOD_PavilionSlat_{i + 1:02d}",
            (-1.5 + i * 0.5, 0.1, ground + 2.45),
            (0.18, 3.0, 0.08),
            mats["wood"],
            parent=root,
        )
    create_box(
        "WOOD_Bench",
        (0.0, -1.85, ground + 0.35),
        (1.6, 0.4, 0.35),
        mats["wood_dark"],
        parent=root,
    )
    create_cylinder(
        "STONE_Lantern",
        (2.2, -1.7, ground + 0.4),
        0.16,
        0.65,
        mats["stone"],
        vertices=8,
        parent=root,
    )
    create_box(
        "LAMP_LanternGlow",
        (2.2, -1.7, ground + 0.78),
        (0.24, 0.24, 0.2),
        mats["lamp"],
        parent=root,
    )
    # Soft steam puffs as pale stacked discs / cones (stylized, not VFX).
    for i, (x, y, s) in enumerate(((-0.4, 0.2, 0.7), (0.5, 0.4, 0.55), (0.0, -0.2, 0.45))):
        create_cone(
            f"CLOTH_SteamPuff_{i + 1:02d}",
            (x, y, ground + 1.1 + i * 0.15),
            0.35 * s,
            0.55 * s,
            mats["cloth"],
            vertices=7,
            parent=root,
        )
    add_pine(mats, root, (-2.5, 1.3, ground), 0.85, 1)


def build_balloon(mats: dict[str, bpy.types.Material]) -> None:
    root = create_root("SCENE_04_BALLOON")
    ground = add_island(mats, root, "scene_04_balloon", top_z=0.15)
    create_icosphere(
        "BALLOON_Envelope",
        (0.3, 0.2, ground + 3.4),
        1.55,
        mats["balloon"],
        subdivisions=1,
        parent=root,
    )
    create_box(
        "WOOD_Basket",
        (0.3, 0.2, ground + 1.25),
        (1.1, 1.1, 0.7),
        mats["wood"],
        parent=root,
    )
    for i, (ox, oy) in enumerate(((-0.35, -0.35), (0.35, -0.35), (-0.35, 0.35), (0.35, 0.35))):
        create_cylinder(
            f"INK_BalloonRope_{i + 1:02d}",
            (0.3 + ox * 0.5, 0.2 + oy * 0.5, ground + 2.2),
            0.03,
            1.8,
            mats["ink"],
            vertices=5,
            parent=root,
        )
    create_box(
        "CLOTH_Tent",
        (-2.0, -0.8, ground + 0.55),
        (1.5, 1.2, 0.9),
        mats["cloth"],
        parent=root,
    )
    create_cone(
        "CLOTH_TentPeak",
        (-2.0, -0.8, ground + 1.25),
        0.95,
        0.7,
        mats["cloth"],
        vertices=4,
        parent=root,
    )
    create_cylinder(
        "STONE_CampRing",
        (1.7, -1.5, ground + 0.12),
        0.55,
        0.12,
        mats["stone"],
        vertices=10,
        parent=root,
    )
    create_box(
        "LAMP_CampGlow",
        (1.7, -1.5, ground + 0.28),
        (0.25, 0.25, 0.2),
        mats["lamp"],
        parent=root,
    )
    create_box(
        "WOOD_Crate",
        (-1.0, 1.4, ground + 0.28),
        (0.7, 0.55, 0.45),
        mats["wood_dark"],
        parent=root,
    )


def export_glb(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        use_selection=False,
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
    )
    print(f"MODEL_EXPORTED {path}")


def main() -> None:
    builders = {
        "scene_01_teahouse": build_teahouse,
        "scene_02_windmill": build_windmill,
        "scene_03_onsen": build_onsen,
        "scene_04_balloon": build_balloon,
    }
    mats = materials()
    for key, builder in builders.items():
        clean_scene()
        # Recreate materials after clean (materials() creates new ones each call)
        mats = materials()
        builder(mats)
        export_glb(PROJECT_ROOT / "assets" / f"{key}.glb")
        mesh_count = sum(1 for o in bpy.context.scene.objects if o.type == "MESH")
        print(f"MODEL_OBJECT_COUNT {key} {mesh_count}")


if __name__ == "__main__":
    main()

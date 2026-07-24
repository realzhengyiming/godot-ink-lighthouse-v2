"""Shared island footprints for the four extra ink dioramas."""

from __future__ import annotations


def _oval(cx: float, cy: float, rx: float, ry: float, n: int = 16, jitter: float = 0.08):
    import math

    pts = []
    for i in range(n):
        a = (i / n) * math.tau
        # slight scallop so shores are not perfect ellipses
        k = 1.0 + jitter * math.sin(i * 1.7 + 0.4)
        pts.append((cx + math.cos(a) * rx * k, cy + math.sin(a) * ry * k))
    return tuple(pts)


# Blender horizontal XY. Godot XZ = (x, -y).
SCENE_ISLANDS_BLENDER: dict[str, tuple[tuple[float, float], ...]] = {
    "scene_01_teahouse": _oval(0.0, 0.0, 4.2, 3.4, 18, 0.11),
    "scene_02_windmill": _oval(0.0, 0.0, 4.0, 3.6, 16, 0.09),
    "scene_03_onsen": _oval(0.0, 0.0, 3.9, 3.5, 17, 0.10),
    "scene_04_balloon": _oval(0.0, 0.0, 3.7, 3.3, 16, 0.12),
}


def points_godot_xz(scene_key: str) -> tuple[tuple[float, float], ...]:
    return tuple((x, -y) for x, y in SCENE_ISLANDS_BLENDER[scene_key])


def shore_markers_godot(scene_key: str, water_y: float = -0.565) -> list[tuple[float, float, float]]:
    pts = points_godot_xz(scene_key)
    return [(x, water_y, z) for i, (x, z) in enumerate(pts) if i % 2 == 0]

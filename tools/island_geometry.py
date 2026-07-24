"""Shared shoreline geometry for the lighthouse model and wave field.

The source points use Blender's horizontal XY plane.  The glTF export converts
Blender ``(x, y, z-up)`` to Godot ``(x, y-up, -z)``.  Consequently shoreline
code in Godot uses ``(x, -blender_y)`` as its local XZ coordinates.

Keeping the polygon here prevents the model and animated shoreline field from
silently drifting apart when the island silhouette is edited.
"""

from __future__ import annotations


RNG_SEED = 7207

ISLAND_POINTS_BLENDER: tuple[tuple[float, float], ...] = (
    (-5.28, -1.72),
    (-4.82, -2.72),
    (-4.08, -2.94),
    (-3.36, -3.82),
    (-2.42, -3.67),
    (-1.42, -4.27),
    (-0.25, -4.05),
    (0.86, -4.45),
    (2.02, -4.01),
    (3.21, -4.02),
    (4.02, -3.18),
    (4.96, -2.61),
    (4.73, -1.62),
    (5.32, -0.76),
    (4.74, 0.22),
    (4.98, 1.22),
    (3.86, 1.93),
    (3.54, 2.86),
    (2.35, 2.76),
    (1.54, 3.42),
    (0.31, 3.08),
    (-0.78, 3.61),
    (-1.60, 3.02),
    (-2.79, 3.23),
    (-3.22, 2.31),
    (-4.46, 2.06),
    (-4.26, 1.08),
    (-5.38, 0.58),
    (-5.02, -0.42),
)


def island_points_godot_xz() -> tuple[tuple[float, float], ...]:
    """Return the exported polygon in Godot-local XZ coordinates."""

    return tuple((x, -blender_y) for x, blender_y in ISLAND_POINTS_BLENDER)

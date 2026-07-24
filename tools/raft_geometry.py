"""Shared raft shoreline polygon for the floating-house model and wave field.

Blender horizontal XY → Godot local XZ as ``(x, -blender_y)``.
"""

from __future__ import annotations


RNG_SEED = 9041

# Slightly irregular rectangle hugging the wooden raft footprint.
RAFT_POINTS_BLENDER: tuple[tuple[float, float], ...] = (
    (-3.35, -3.15),
    (-2.10, -3.28),
    (-0.55, -3.22),
    (1.05, -3.30),
    (2.40, -3.18),
    (3.35, -2.95),
    (3.48, -1.55),
    (3.42, -0.15),
    (3.50, 1.35),
    (3.30, 2.85),
    (2.05, 3.18),
    (0.45, 3.25),
    (-1.15, 3.20),
    (-2.55, 3.05),
    (-3.40, 2.70),
    (-3.52, 1.20),
    (-3.45, -0.35),
    (-3.50, -1.75),
)


def raft_points_godot_xz() -> tuple[tuple[float, float], ...]:
    return tuple((x, -blender_y) for x, blender_y in RAFT_POINTS_BLENDER)


def raft_shore_markers_godot(water_local_y: float = -0.565) -> list[tuple[float, float, float]]:
    """Sparse splash markers around the raft edge in Godot local space."""

    points = raft_points_godot_xz()
    # Take every other point so splash events stay readable.
    return [(x, water_local_y, z) for index, (x, z) in enumerate(points) if index % 2 == 0]

"""Bake the irregular island shoreline into a compact RGBA lookup field.

Channel contract:

* R: unsigned distance to the closest shore, normalized by MAX_DISTANCE
* G: normalized arc length of the closest point around the shoreline
* B: closest edge's outward normal angle, mapped from [-PI, PI] to [0, 1]
* A: 1 inside the island polygon, 0 outside

The transparent wave overlay reads this texture instead of evaluating all 29
polygon edges for every fragment.  The field is deterministic and rotates with
the diorama because the overlay is a child of the same 3D root.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image

from island_geometry import island_points_godot_xz


SIZE = 1024
FIELD_EXTENT = 8.0
MAX_DISTANCE = 3.2
OUTPUT = Path(__file__).resolve().parents[1] / "textures" / "shoreline_field.png"


def bake_field() -> Image.Image:
    polygon = np.asarray(island_points_godot_xz(), dtype=np.float32)
    rows = np.linspace(-FIELD_EXTENT, FIELD_EXTENT, SIZE, dtype=np.float32)
    columns = np.linspace(-FIELD_EXTENT, FIELD_EXTENT, SIZE, dtype=np.float32)
    x_grid, z_grid = np.meshgrid(columns, rows)

    minimum_distance_squared = np.full((SIZE, SIZE), np.inf, dtype=np.float32)
    nearest_along = np.zeros((SIZE, SIZE), dtype=np.float32)
    nearest_angle = np.zeros((SIZE, SIZE), dtype=np.float32)
    inside = np.zeros((SIZE, SIZE), dtype=bool)

    edges = np.roll(polygon, -1, axis=0) - polygon
    edge_lengths = np.linalg.norm(edges, axis=1)
    perimeter = float(edge_lengths.sum())
    cumulative = np.concatenate(
        (np.zeros(1, dtype=np.float32), np.cumsum(edge_lengths[:-1], dtype=np.float32))
    )

    for index, (start, edge, edge_length) in enumerate(
        zip(polygon, edges, edge_lengths, strict=True)
    ):
        edge_length_squared = max(float(edge_length * edge_length), 1.0e-8)
        relative_x = x_grid - start[0]
        relative_z = z_grid - start[1]
        projection = np.clip(
            (relative_x * edge[0] + relative_z * edge[1]) / edge_length_squared,
            0.0,
            1.0,
        )
        offset_x = relative_x - edge[0] * projection
        offset_z = relative_z - edge[1] * projection
        distance_squared = offset_x * offset_x + offset_z * offset_z
        closer = distance_squared < minimum_distance_squared

        # The exported polygon is clockwise, so its left-hand edge normal
        # points out of the island.
        normal_x = -edge[1] / edge_length
        normal_z = edge[0] / edge_length
        angle = math.atan2(float(normal_z), float(normal_x))
        along = (cumulative[index] + projection * edge_length) / perimeter

        minimum_distance_squared = np.where(
            closer,
            distance_squared,
            minimum_distance_squared,
        )
        nearest_along = np.where(closer, along, nearest_along)
        nearest_angle = np.where(closer, angle, nearest_angle)

        end = start + edge
        crossing = (start[1] > z_grid) != (end[1] > z_grid)
        intersection_x = (
            (end[0] - start[0])
            * (z_grid - start[1])
            / (end[1] - start[1] + 1.0e-12)
            + start[0]
        )
        inside ^= crossing & (x_grid < intersection_x)

    distance = np.sqrt(minimum_distance_squared)
    encoded = np.empty((SIZE, SIZE, 4), dtype=np.uint8)
    encoded[..., 0] = np.clip(distance / MAX_DISTANCE * 255.0, 0.0, 255.0)
    encoded[..., 1] = np.clip(nearest_along * 255.0, 0.0, 255.0)
    encoded[..., 2] = np.clip(
        (nearest_angle + math.pi) / math.tau * 255.0,
        0.0,
        255.0,
    )
    encoded[..., 3] = np.where(inside, 255, 0).astype(np.uint8)
    return Image.fromarray(encoded, mode="RGBA")


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    bake_field().save(OUTPUT, optimize=True)
    print(
        "SHORELINE_FIELD "
        f"path={OUTPUT} size={SIZE} extent={FIELD_EXTENT} "
        f"max_distance={MAX_DISTANCE}"
    )


if __name__ == "__main__":
    main()

"""Measure composition and create a side-by-side QA sheet."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def foreground_bbox(image: Image.Image) -> tuple[float, float, float, float]:
    rgb = np.asarray(image.convert("RGB"), dtype=np.float32)
    luminance = rgb @ np.array([0.2126, 0.7152, 0.0722])
    # This style deliberately keeps the page below luma 95 while the warm
    # stone miniature stays above it. A fixed visual threshold is more stable
    # here than color-distance percentiles, which can mistake strong paper
    # fibres for foreground.
    mask = luminance > 95.0
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return (0.0, 0.0, 0.0, 0.0)
    width, height = image.size
    return (
        xs.min() / width,
        ys.min() / height,
        (xs.max() + 1) / width,
        (ys.max() + 1) / height,
    )


reference_path = Path(sys.argv[1])
render_path = Path(sys.argv[2])
output_path = Path(sys.argv[3])

reference = Image.open(reference_path).convert("RGB")
render = Image.open(render_path).convert("RGB")
render = render.resize(reference.size, Image.Resampling.LANCZOS)

sheet = Image.new("RGB", (reference.width * 2, reference.height), "#182f47")
sheet.paste(reference, (0, 0))
sheet.paste(render, (reference.width, 0))
draw = ImageDraw.Draw(sheet)
draw.rectangle((0, 0, 170, 38), fill="#f1e8d4")
draw.rectangle((reference.width, 0, reference.width + 170, 38), fill="#f1e8d4")
draw.text((12, 9), "REFERENCE", fill="#243942")
draw.text((reference.width + 12, 9), "GODOT V2", fill="#243942")
sheet.save(output_path, optimize=True)

print(f"REFERENCE_BBOX={foreground_bbox(reference)}")
print(f"RENDER_BBOX={foreground_bbox(render)}")
print(f"QA_SHEET={output_path}")

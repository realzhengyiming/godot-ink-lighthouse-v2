"""Extract a neutral portrait paper swatch from the user's reference background.

Only the empty upper portion is sampled. The result is mirrored vertically so
the joins are continuous, then normalized around middle gray. It contains no
lighthouse pixels and can be sampled once across the final page.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps, ImageStat


reference_path = Path(sys.argv[1])
output_path = Path(sys.argv[2])

reference = Image.open(reference_path).convert("L")
sample_height = min(512, reference.height // 3)
sample = reference.crop((0, 0, reference.width, sample_height))

strips: list[Image.Image] = []
while sum(strip.height for strip in strips) < reference.height:
    strips.append(sample if len(strips) % 2 == 0 else ImageOps.flip(sample))

page = Image.new("L", reference.size, 128)
y = 0
for strip in strips:
    remaining = reference.height - y
    if remaining <= 0:
        break
    piece = strip if strip.height <= remaining else strip.crop((0, 0, strip.width, remaining))
    page.paste(piece, (0, y))
    y += piece.height

mean = ImageStat.Stat(page).mean[0]
page = page.point(lambda value: max(0, min(255, round(128 + value - mean))))
page = ImageEnhance.Contrast(page).enhance(0.96)
output_path.parent.mkdir(parents=True, exist_ok=True)
page.save(output_path, optimize=True)
print(output_path)

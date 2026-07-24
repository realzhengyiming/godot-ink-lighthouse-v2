"""Generate seamless fine-paper and ink-breakup textures for the V2 lookdev.

The paper texture is deliberately high-pass: there is no broad value layer that
could turn the navy background into cloudy smoke.  The breakup texture is used
with triplanar world-space coordinates, so hatch gaps stay on the miniature.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter


SIZE = 1024
SEED = 47071
TEXTURE_DIR = Path(__file__).resolve().parents[1] / "textures"


def clipped(value: float) -> int:
    return max(0, min(255, round(value)))


def fine_high_pass_noise(size: int, rng: random.Random) -> Image.Image:
    """Return zero-bias, seamless-looking high-frequency paper grain."""
    raw_values = [clipped(rng.gauss(128.0, 10.5)) for _ in range(size * size)]
    raw = Image.new("L", (size, size))
    raw.putdata(raw_values)

    # Subtract the blurred copy. This removes broad luminance drift and leaves
    # only paper tooth in roughly the 1–4 pixel range.
    broad = raw.filter(ImageFilter.GaussianBlur(radius=3.2))
    high = ImageChops.subtract(raw, broad, scale=1.0, offset=128)
    return high.filter(ImageFilter.GaussianBlur(radius=0.28))


def draw_wrapped_line(
    draw: ImageDraw.ImageDraw,
    start: tuple[float, float],
    end: tuple[float, float],
    fill: int,
    width: int = 1,
) -> None:
    """Draw a fibre plus wrapped copies, making boundary crossings tile cleanly."""
    for offset_x in (-SIZE, 0, SIZE):
        for offset_y in (-SIZE, 0, SIZE):
            draw.line(
                (
                    start[0] + offset_x,
                    start[1] + offset_y,
                    end[0] + offset_x,
                    end[1] + offset_y,
                ),
                fill=fill,
                width=width,
            )


def make_paper_texture(rng: random.Random) -> Image.Image:
    grain = fine_high_pass_noise(SIZE, rng)
    fibres = Image.new("L", (SIZE, SIZE), 128)
    draw = ImageDraw.Draw(fibres)

    # Many short, faint fibres read as paper at high output resolution. Their
    # orientations vary, but horizontal fibres remain slightly more common.
    for _ in range(7200):
        x = rng.uniform(0.0, SIZE)
        y = rng.uniform(0.0, SIZE)
        length = rng.uniform(3.0, 31.0)
        angle = rng.gauss(0.0, 0.24)
        if rng.random() < 0.18:
            angle += math.pi * 0.5
            length *= 0.55
        shade = rng.choice((116, 119, 122, 134, 137, 140))
        end = (x + math.cos(angle) * length, y + math.sin(angle) * length)
        draw_wrapped_line(draw, (x, y), end, shade)

    fibres = fibres.filter(ImageFilter.GaussianBlur(radius=0.42))
    paper = Image.blend(grain, fibres, 0.34)

    # Normalize tightly around mid-gray. The post shader controls the visible
    # strength; the source itself never contains dark stains or bright clouds.
    source = list(paper.getdata())
    mean = sum(source) / len(source)
    normalized = [clipped(128.0 + (value - mean) * 1.65) for value in source]
    paper.putdata(normalized)
    return paper


def make_hatch_breakup(rng: random.Random) -> Image.Image:
    """Make fine clustered breakup for broken, absorbed-looking ink strokes."""
    coarse = Image.new("L", (48, 48))
    coarse.putdata([rng.randrange(68, 189) for _ in range(48 * 48)])
    coarse = coarse.resize((SIZE, SIZE), Image.Resampling.BICUBIC)

    medium = Image.new("L", (192, 192))
    medium.putdata([rng.randrange(82, 175) for _ in range(192 * 192)])
    medium = medium.resize((SIZE, SIZE), Image.Resampling.BICUBIC)
    clustered = Image.blend(coarse, medium, 0.34)

    specks = Image.new("L", (SIZE, SIZE), 128)
    draw = ImageDraw.Draw(specks)
    for _ in range(5400):
        x = rng.uniform(0.0, SIZE)
        y = rng.uniform(0.0, SIZE)
        radius = rng.uniform(0.4, 2.2)
        value = rng.choice((96, 104, 151, 160))
        for offset_x in (-SIZE, 0, SIZE):
            for offset_y in (-SIZE, 0, SIZE):
                draw.ellipse(
                    (
                        x - radius + offset_x,
                        y - radius + offset_y,
                        x + radius + offset_x,
                        y + radius + offset_y,
                    ),
                    fill=value,
                )
    specks = specks.filter(ImageFilter.GaussianBlur(radius=0.65))
    breakup = Image.blend(clustered, specks, 0.19)
    values = list(breakup.getdata())
    mean = sum(values) / len(values)
    breakup.putdata([clipped(128.0 + (value - mean) * 1.48) for value in values])
    return breakup


def main() -> None:
    rng = random.Random(SEED)
    TEXTURE_DIR.mkdir(parents=True, exist_ok=True)

    outputs = {
        "paper_fibers.png": make_paper_texture(rng),
        "hatch_broken.png": make_hatch_breakup(rng),
    }
    for name, image in outputs.items():
        output = TEXTURE_DIR / name
        image.save(output, optimize=True)
        print(output)


if __name__ == "__main__":
    main()

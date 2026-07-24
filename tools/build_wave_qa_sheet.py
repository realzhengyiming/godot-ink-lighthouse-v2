"""Build the shoreline-wave contact sheet, review GIF and frame-diff report."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


PROJECT_ROOT = Path(__file__).resolve().parents[1]
QA_DIR = PROJECT_ROOT / "renders" / "wave-qa"
CROP_BOX = (260, 480, 760, 1050)


def main() -> None:
    files = sorted(QA_DIR.glob("wave-t*.png"))
    if not files:
        raise SystemExit("No wave phase frames found.")

    frames = [Image.open(path).convert("RGB") for path in files]
    thumbs = [
        frame.crop(CROP_BOX).resize((500, 570), Image.Resampling.NEAREST)
        for frame in frames
    ]
    columns = 3
    rows = (len(thumbs) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * 500, rows * 570), "#182f47")
    draw = ImageDraw.Draw(sheet)
    for index, (path, thumb) in enumerate(zip(files, thumbs, strict=True)):
        x = (index % columns) * 500
        y = (index // columns) * 570
        sheet.paste(thumb, (x, y))
        draw.rectangle((x, y, x + 130, y + 26), fill="#efe5ce")
        draw.text((x + 8, y + 6), path.stem, fill="#203746")
    contact_path = QA_DIR / "wave-phases-contact.png"
    sheet.save(contact_path, optimize=True)

    gif_frames = [
        frame.resize((512, 768), Image.Resampling.LANCZOS)
        for frame in frames
    ]
    gif_path = QA_DIR / "wave-phases-preview.gif"
    gif_frames[0].save(
        gif_path,
        save_all=True,
        append_images=gif_frames[1:],
        duration=420,
        loop=0,
        optimize=True,
    )

    baseline = np.asarray(frames[0], dtype=np.int16)
    for path, frame in zip(files[1:], frames[1:], strict=True):
        current = np.asarray(frame, dtype=np.int16)
        difference = np.max(np.abs(current - baseline), axis=2)
        upper = difference[:480]
        region = difference[480:1050, 260:760]
        print(
            "WAVE_QA "
            f"frame={path.name} "
            f"changed_full={float((difference > 2).mean() * 100):.4f}% "
            f"changed_upper={float((upper > 2).mean() * 100):.4f}% "
            f"changed_roi={float((region > 2).mean() * 100):.4f}% "
            f"max_delta={int(difference.max())}"
        )

    print(f"WAVE_QA_CONTACT={contact_path}")
    print(f"WAVE_QA_GIF={gif_path}")


if __name__ == "__main__":
    main()

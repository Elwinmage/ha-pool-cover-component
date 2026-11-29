#!/usr/bin/env python3
"""Generate the home-assistant/brands artwork for this integration.

The icon is an original drawing rather than a borrowed logo: a pool seen from
above, half of it still open water and half already under the bubble cover,
which is exactly the distinction the integration reports.  Everything is drawn
from primitives at a large size and downsampled, so the result stays clean at
the sizes the brands repository asks for.

Since Home Assistant 2026.3 a custom integration ships these itself, in a
``brand/`` folder inside the integration directory, so they travel with the
release bundle and no pull request to home-assistant/brands is needed.

Usage::

    python3 tools/make_brand_icons.py custom_components/pool_cover/brand
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

CANVAS = 2048
WATER_TOP = (53, 198, 192)
WATER_BOTTOM = (14, 116, 144)
COVER_TOP = (49, 86, 170)
COVER_BOTTOM = (22, 48, 107)
EDGE = (155, 190, 255)
BUBBLE = (92, 132, 214)
WORDMARK = (30, 90, 156)
WORDMARK_DARK = (126, 190, 255)
TEXT = "Pool Cover"
FONTS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
)


def gradient(width: int, height: int, top: tuple, bottom: tuple) -> Image.Image:
    """Return a vertical gradient between two colours."""
    ramp = np.linspace(0.0, 1.0, height)[:, None, None]
    array = (1.0 - ramp) * np.array(top) + ramp * np.array(bottom)
    return Image.fromarray(np.repeat(array.astype(np.uint8), width, axis=1))


def rounded_mask(side: int, radius: float) -> Image.Image:
    """Return a rounded square mask."""
    mask = Image.new("L", (side, side), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, side - 1, side - 1], radius, fill=255)
    return mask


def draw_panel(side: int) -> Image.Image:
    """Draw the pool itself: open water on the left, cover on the right."""
    split = round(0.52 * side)
    panel = gradient(side, side, WATER_TOP, WATER_BOTTOM)
    cover = gradient(side, side, COVER_TOP, COVER_BOTTOM)
    panel.paste(cover.crop((split, 0, side, side)), (split, 0))

    overlay = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    pen = ImageDraw.Draw(overlay)

    # Ripples, kept clear of the cover edge so the two halves stay readable.
    limit = split - round(0.05 * side)
    amplitude, period = 0.022 * side, 0.30 * side
    for fraction in (0.30, 0.52, 0.74):
        base = fraction * side
        points = [
            (x, base + amplitude * np.sin(2 * np.pi * x / period))
            for x in range(round(0.08 * side), limit, 6)
        ]
        pen.line(points, fill=(255, 255, 255, 60), width=round(0.016 * side), joint="curve")

    # The bubbles that give the cover its name.
    step, radius = round(0.088 * side), round(0.024 * side)
    for x in range(split + round(0.055 * side), side, step):
        for y in range(round(0.06 * side), side, step):
            pen.ellipse([x - radius, y - radius, x + radius, y + radius], fill=(*BUBBLE, 150))

    # The leading edge of the cover, where the detection actually happens.
    pen.rectangle([split, 0, split + round(0.018 * side), side], fill=(*EDGE, 240))

    merged = Image.alpha_composite(panel.convert("RGBA"), overlay)
    merged.putalpha(rounded_mask(side, 0.20 * side))
    return merged


def draw_icon(size: int) -> Image.Image:
    """Return the square icon at the requested size."""
    margin = round(0.05 * CANVAS)
    base = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    panel = draw_panel(CANVAS - 2 * margin)
    base.paste(panel, (margin, margin), panel)
    return base.resize((size, size), Image.LANCZOS)


def load_font(size: int) -> ImageFont.FreeTypeFont:
    """Return a bold sans-serif font, falling back to the bundled default."""
    for path in FONTS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


def draw_logo(width: int, height: int, dark: bool = False) -> Image.Image:
    """Return the wordmark: the icon next to the integration name.

    The ``dark`` variant lightens the text, which would otherwise be a deep
    blue sitting on a dark background.
    """
    scale = 4
    canvas = Image.new("RGBA", (width * scale, height * scale), (0, 0, 0, 0))
    side = round(height * scale * 0.80)
    icon = draw_icon(side)
    top = (height * scale - side) // 2
    canvas.paste(icon, (top, top), icon)

    pen = ImageDraw.Draw(canvas)
    left = top + side + round(side * 0.18)
    available = canvas.width - left - round(side * 0.10)

    # Shrink the wordmark until it fits beside the icon, whatever the ratio
    # of the requested canvas: a fixed size overflows as soon as it changes.
    size = round(side * 0.42)
    while size > 8:
        font = load_font(size)
        if pen.textlength(TEXT, font=font) <= available:
            break
        size = round(size * 0.92)

    colour = WORDMARK_DARK if dark else WORDMARK
    pen.text((left, canvas.height / 2), TEXT, font=font, fill=(*colour, 255), anchor="lm")
    return canvas.resize((width, height), Image.LANCZOS)


def main(argv: list[str]) -> int:
    """Entry point."""
    if len(argv) < 2:
        print(__doc__)
        return 2

    target = Path(argv[1])
    target.mkdir(parents=True, exist_ok=True)
    written = {
        "icon.png": draw_icon(256),
        "icon@2x.png": draw_icon(512),
        "logo.png": draw_logo(512, 256),
        "logo@2x.png": draw_logo(1024, 512),
        "dark_logo.png": draw_logo(512, 256, dark=True),
        "dark_logo@2x.png": draw_logo(1024, 512, dark=True),
    }
    for name, image in written.items():
        path = target / name
        image.save(path, optimize=True)
        print(f"{path}  {image.size[0]}x{image.size[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

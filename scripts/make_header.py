"""Build the README header from the scanned print.

Crops the paper margin, darkens the left side slightly for legibility, draws
the name and subtitle, and writes a compressed JPEG.

Usage: python3 scripts/make_header.py
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "assets" / "header.png"
OUTPUT = ROOT / "assets" / "header.jpg"
FONTS = ROOT / "assets" / "fonts"

NAME = "Devin Leopold"
SUBTITLE = "SOFTWARE ENGINEERING FOR ECOLOGY & CONSERVATION"

NAME_FONT = FONTS / "Sora.ttf"  # variable font
NAME_WEIGHT = 400
SUBTITLE_FONT = FONTS / "IBMPlexMono-Regular.ttf"

NAME_COLOR = (245, 234, 216)  # paper cream
SUBTITLE_COLOR = (222, 172, 108)  # print gold
SHADE_COLOR = (6, 12, 12)

OUTPUT_WIDTH = 2400
INSET = 10  # extra pixels trimmed inside the detected print edge

# Layout, as fractions of the output height unless noted.
NAME_SIZE = 0.205
SUBTITLE_SIZE = 0.039
SUBTITLE_TRACKING = 0.14  # em
GAP = 0.05
CENTER_Y = 0.30
LEFT = 0.04  # fraction of width
SHADE_WIDTH = 0.62  # fraction of width the left fade covers
SHADE_STRENGTH = 0.55
SCRIM_PAD = 0.07  # padding around the text block, fraction of height
SCRIM_BLUR = 0.09  # feather radius, fraction of height
SCRIM_STRENGTH = 0.7


def print_bounds(img: Image.Image) -> tuple[int, int, int, int]:
    """Return the box of the dark printed area, excluding the paper margin."""
    dark = np.asarray(img.convert("L")) < 150
    xs = np.where(dark.mean(axis=0) > 0.5)[0]
    ys = np.where(dark.mean(axis=1) > 0.5)[0]
    return (
        int(xs.min()) + INSET,
        int(ys.min()) + INSET,
        int(xs.max()) + 1 - INSET,
        int(ys.max()) + 1 - INSET,
    )


def shade_left(img: Image.Image) -> Image.Image:
    """Fade the left side toward near-black so text sits on a calm field."""
    x = np.linspace(0, 1, img.width) / SHADE_WIDTH
    alpha = SHADE_STRENGTH * (1 - np.clip(x, 0, 1)) ** 2
    alpha = np.broadcast_to(alpha[None, :, None], (img.height, img.width, 3))
    arr = np.asarray(img).astype(float)
    arr = arr * (1 - alpha) + np.array(SHADE_COLOR) * alpha
    return Image.fromarray(arr.round().astype(np.uint8))


def scrim(img: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    """Darken a feathered region behind the text so it reads over the art."""
    pad = round(img.height * SCRIM_PAD)
    mask = Image.new("L", img.size, 0)
    x0, y0, x1, y1 = box
    ImageDraw.Draw(mask).rounded_rectangle(
        (x0 - pad, y0 - pad, x1 + pad, y1 + pad), radius=pad, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(img.height * SCRIM_BLUR))
    alpha = (np.asarray(mask).astype(float) / 255 * SCRIM_STRENGTH)[..., None]
    arr = np.asarray(img).astype(float)
    arr = arr * (1 - alpha) + np.array(SHADE_COLOR) * alpha
    return Image.fromarray(arr.round().astype(np.uint8))


def tracked_width(draw, text, font, tracking):
    return sum(draw.textlength(ch, font=font) for ch in text) + tracking * (len(text) - 1)


def draw_tracked(draw, xy, text, font, fill, tracking):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + tracking


def main() -> None:
    img = Image.open(SOURCE).convert("RGB")
    img = img.crop(print_bounds(img))
    height = round(img.height * OUTPUT_WIDTH / img.width)
    img = img.resize((OUTPUT_WIDTH, height), Image.Resampling.LANCZOS)
    img = shade_left(img)

    draw = ImageDraw.Draw(img)
    name_font = ImageFont.truetype(str(NAME_FONT), round(height * NAME_SIZE))
    name_font.set_variation_by_axes([NAME_WEIGHT])
    sub_size = round(height * SUBTITLE_SIZE)
    sub_font = ImageFont.truetype(str(SUBTITLE_FONT), sub_size)

    left = round(OUTPUT_WIDTH * LEFT)
    name_box = draw.textbbox((0, 0), NAME, font=name_font)
    sub_box = draw.textbbox((0, 0), SUBTITLE, font=sub_font)
    name_h = name_box[3] - name_box[1]
    sub_h = sub_box[3] - sub_box[1]
    gap = round(height * GAP)
    top = round(height * CENTER_Y - (name_h + gap + sub_h) / 2)
    tracking = sub_size * SUBTITLE_TRACKING
    width = max(name_box[2] - name_box[0],
                tracked_width(draw, SUBTITLE, sub_font, tracking))
    img = scrim(img, (left, top, round(left + width), top + name_h + gap + sub_h))
    draw = ImageDraw.Draw(img)

    draw.text((left - name_box[0], top - name_box[1]), NAME,
              font=name_font, fill=NAME_COLOR)
    sub_top = top + name_h + gap
    draw_tracked(draw, (left - sub_box[0] + 4, sub_top - sub_box[1]), SUBTITLE,
                 sub_font, SUBTITLE_COLOR, tracking)

    img.save(OUTPUT, "JPEG", quality=86, optimize=True, progressive=True)
    print(f"Wrote {OUTPUT.relative_to(ROOT)} ({img.width}x{img.height}, "
          f"{OUTPUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()

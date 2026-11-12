"""Rendert eine Vorschau der Pet-Pixel-Art (PIL)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from remmy.pet.sprites import ANIMALS, ITEMS, validate  # noqa: E402


def render(sprite, scale):
    rows = sprite["rows"]
    h, w = len(rows), len(rows[0])
    img = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                d.rectangle([x * scale, y * scale, x * scale + scale - 1, y * scale + scale - 1],
                            fill=sprite["palette"][ch])
    return img


if __name__ == "__main__":
    out = sys.argv[1]
    font = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Medium.otf", 22)
    S = 8
    for _, (n, s) in {**ANIMALS, **ITEMS}.items():
        validate(s)
    sheet = Image.new("RGBA", (1400, 560), "#f5f6f8")
    d = ImageDraw.Draw(sheet)
    x = 40
    for key, (name, s) in ANIMALS.items():
        im = render(s, S)
        sheet.alpha_composite(im, (x, 40))
        d.text((x + im.width // 2, 40 + im.height + 14), name, fill="#1a1d23", font=font, anchor="mt")
        x += im.width + 70
    x = 40
    for key, (name, s) in ITEMS.items():
        im = render(s, 6)
        y = 330 + (200 - im.height)
        sheet.alpha_composite(im, (x, y))
        d.text((x + im.width // 2, 548), name, fill="#687080", font=font, anchor="mb")
        x += im.width + 60
    sheet.save(out)
    print(out)

"""Erzeugt remmy/assets/remmy.png und remmy.ico (Pillow)."""
import os
from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(__file__), "..", "remmy", "assets")
S = 1024


def rr(d, box, r, fill):
    d.rounded_rectangle(box, radius=r, fill=fill)


def make(size=S):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    # Hintergrund mit sanftem Verlauf
    bg = Image.new("RGBA", (size, size))
    top, bot = (108, 106, 236), (72, 70, 192)
    px = bg.load()
    for y in range(size):
        t = y / (size - 1)
        col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,)
        for x in range(size):
            px[x, y] = col
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=int(size * .23), fill=255)
    img.paste(bg, (0, 0), mask)
    d = ImageDraw.Draw(img, "RGBA")
    s = size
    # hintere Karte
    rr(d, (s * .34, s * .2, s * .82, s * .62), int(s * .07), (255, 255, 255, 120))
    # vordere Karte
    rr(d, (s * .18, s * .36, s * .66, s * .8), int(s * .07), (255, 255, 255, 255))
    # Haken
    w = int(s * .055)
    pts = [(s * .29, s * .58), (s * .38, s * .67), (s * .55, s * .49)]
    d.line(pts, fill=(86, 84, 212, 255), width=w, joint="curve")
    for p in (pts[0], pts[-1]):
        d.ellipse((p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2), fill=(86, 84, 212, 255))
    return img


if __name__ == "__main__":
    big = make()
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(OUT, "remmy.png"))
    big.save(os.path.join(OUT, "remmy.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("ok")

"""Procedural textures for the template (no downloaded art): moon surface, ground noise, soft glow dot,
emote bubbles (漫画式表情气泡).
Run:  python gen_textures.py <out_dir>
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".cache", "fonts")


def fbm(size, octaves=5, seed=1, base=4, wrap=True):
    """Fractal value noise in 0..1 (tiles horizontally and vertically when wrap=True)."""
    rng = np.random.default_rng(seed)
    out = np.zeros((size, size), np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        n = base * (2 ** o)
        g = rng.random((n, n)).astype(np.float32)
        if wrap:
            g = np.pad(g, ((0, 1), (0, 1)), mode="wrap")
            img = Image.fromarray((g * 255).astype(np.uint8)).resize((size + size // n, size + size // n), Image.BICUBIC)
            a = np.asarray(img, np.float32)[:size, :size] / 255.0
        else:
            a = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((size, size), Image.BICUBIC), np.float32) / 255.0
        out += a * amp
        total += amp
        amp *= 0.5
    return out / total


def moon(size=512):
    n = fbm(size, 5, seed=7, base=3)
    maria = np.clip((n - 0.5) * 4.0, 0, 1)            # large dark seas
    fine = fbm(size, 4, seed=21, base=24)
    v = 0.92 - 0.30 * maria + (fine - 0.5) * 0.10
    rng = np.random.default_rng(5)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    for _ in range(46):                                # craters: bright floor, dark rim shadow
        cx, cy, r = rng.random() * size, rng.random() * size, rng.uniform(3, 15)
        dx = np.minimum(np.abs(xx - cx), size - np.abs(xx - cx))
        d = np.sqrt(dx ** 2 + (yy - cy) ** 2) / r
        v += 0.07 * np.exp(-(d * 1.6) ** 2) - 0.06 * np.exp(-((d - 1.0) * 5.0) ** 2)
    v = np.clip(v, 0, 1)
    rgb = np.stack([v, v * 0.985, v * 0.94], -1)       # faint warm tint
    return Image.fromarray((rgb * 255).astype(np.uint8))


def ground_noise(size=512):
    """Greyscale macro variation, tiles; multiplied onto a flat colour so big floors do not look like plastic."""
    a = fbm(size, 5, seed=11, base=4)
    b = fbm(size, 4, seed=12, base=32)
    v = np.clip(0.5 + (a - 0.5) * 0.9 + (b - 0.5) * 0.35, 0, 1)
    return Image.fromarray((v * 255).astype(np.uint8))


def glow(size=256):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    d = np.sqrt((xx - size / 2 + 0.5) ** 2 + (yy - size / 2 + 0.5) ** 2) / (size / 2)
    v = np.clip(1 - d, 0, 1) ** 2.2
    return Image.fromarray((v * 255).astype(np.uint8))


# ----------------------------------------------------------------------------- emote bubbles
EMOTES = ["exclaim", "question", "dots", "heart", "anger", "sweat", "music", "idea", "sleep", "star", "cry", "laugh", "gloom", "shock"]
INK = (46, 40, 36, 255)


def _glyph(d, text, cx, cy, size, fill, font="ZCOOLKuaiLe-Regular.ttf", S=4):
    f = ImageFont.truetype(os.path.join(FONT_DIR, font), size * S)
    box = d.textbbox((0, 0), text, font=f)
    d.text((cx * S - (box[0] + box[2]) / 2, cy * S - (box[1] + box[3]) / 2), text, font=f, fill=fill)


def emote(name, size=256, S=4):
    """A white speech bubble with one symbol. Drawn 4x and downsampled for clean edges."""
    W = size * S
    im = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def P(*pts):
        return [(x * S, y * S) for x, y in pts]

    def circle(cx, cy, r, fill):
        d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=fill)

    # bubble + tail (ink outline first, then white body)
    d.polygon(P((92, 196), (150, 196), (104, 250)), fill=INK)
    d.ellipse([12 * S, 8 * S, 244 * S, 214 * S], fill=INK)
    d.ellipse([20 * S, 16 * S, 236 * S, 206 * S], fill=(255, 255, 255, 255))
    d.polygon(P((101, 190), (141, 196), (108, 236)), fill=(255, 255, 255, 255))
    cx, cy = 128, 110
    red, blue, gold, grey = (226, 62, 48, 255), (64, 150, 232, 255), (246, 186, 40, 255), (120, 120, 126, 255)
    if name == "exclaim":
        d.polygon(P((112, 48), (144, 48), (136, 132), (120, 132)), fill=red)
        circle(128, 160, 15, red)
    elif name == "question":
        _glyph(d, "?", cx, cy, 150, blue, S=S)
    elif name == "shock":
        _glyph(d, "!?", cx, cy, 120, red, S=S)
    elif name == "dots":
        for i in (-1, 0, 1):
            circle(cx + i * 46, cy + 6, 15, grey)
    elif name == "heart":
        pink = (240, 84, 120, 255)
        circle(103, 92, 30, pink)
        circle(153, 92, 30, pink)
        d.polygon(P((76, 106), (180, 106), (128, 170)), fill=pink)
    elif name == "anger":
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            ox, oy = cx + sx * 44, cy + sy * 44
            start = {(-1, -1): 0, (1, -1): 90, (1, 1): 180, (-1, 1): 270}[(sx, sy)]
            d.arc([(ox - 34) * S, (oy - 34) * S, (ox + 34) * S, (oy + 34) * S], start, start + 90, fill=red, width=14 * S)
    elif name in ("sweat", "cry"):
        drops = [(128, 118, 34)] if name == "sweat" else [(96, 122, 26), (160, 122, 26)]
        for x, y, r in drops:
            circle(x, y + r * 0.35, r, blue)
            d.polygon(P((x - r * 0.86, y), (x + r * 0.86, y), (x, y - r * 1.9)), fill=blue)
            circle(x - r * 0.35, y + r * 0.45, r * 0.22, (255, 255, 255, 230))
    elif name == "music":
        teal = (40, 150, 140, 255)
        d.ellipse([84 * S, 132 * S, 128 * S, 164 * S], fill=teal)
        d.rectangle([118 * S, 54 * S, 128 * S, 150 * S], fill=teal)
        d.polygon(P((128, 54), (176, 84), (176, 106), (128, 78)), fill=teal)
    elif name == "idea":
        for k in range(8):
            a = math.radians(k * 45 - 90)
            if 0.3 < math.sin(a):          # no rays through the base
                continue
            d.line(P((cx + math.cos(a) * 60, 96 + math.sin(a) * 60), (cx + math.cos(a) * 78, 96 + math.sin(a) * 78)), fill=gold, width=7 * S)
        circle(cx, 96, 42, gold)
        d.rectangle([110 * S, 134 * S, 146 * S, 160 * S], fill=grey)
        d.rectangle([116 * S, 160 * S, 140 * S, 170 * S], fill=INK)
    elif name == "sleep":
        _glyph(d, "Z", 96, 132, 84, blue, S=S)
        _glyph(d, "z", 146, 96, 70, blue, S=S)
        _glyph(d, "z", 180, 66, 50, blue, S=S)
    elif name == "star":
        pts = []
        for k in range(8):
            a = math.radians(k * 45 - 90)
            r = 66 if k % 2 == 0 else 20
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        d.polygon(P(*pts), fill=gold)
    elif name == "laugh":
        _glyph(d, "哈", cx, cy - 2, 124, (240, 130, 30, 255), S=S)
    elif name == "gloom":
        navy = (58, 66, 110, 255)
        for i, h in zip((-2, -1, 0, 1, 2), (70, 96, 112, 90, 64)):
            d.rounded_rectangle([(cx + i * 30 - 6) * S, 52 * S, (cx + i * 30 + 6) * S, (52 + h) * S], radius=6 * S, fill=navy)
    return im.resize((size, size), Image.LANCZOS)


def main(out):
    os.makedirs(out, exist_ok=True)
    moon().save(os.path.join(out, "T_SI_Moon.png"))
    ground_noise().save(os.path.join(out, "T_SI_GroundNoise.png"))
    glow().save(os.path.join(out, "T_SI_Glow.png"))
    for e in EMOTES:
        emote(e).save(os.path.join(out, "T_SI_Emote_%s.png" % e))
    sheet = Image.new("RGBA", (256 * 7, 512), (70, 90, 110, 255))
    for i, e in enumerate(EMOTES):
        sheet.alpha_composite(emote(e), ((i % 7) * 256, (i // 7) * 256))
    sheet.save(os.path.join(out, "_emote_sheet.png"))
    print("textures ->", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".cache", "gen"))

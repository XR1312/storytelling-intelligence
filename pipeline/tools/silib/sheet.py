#!/usr/bin/env python3
"""Contact sheet: tile the screenshots of a folder into one image so a whole playtest can be reviewed at a glance.

    python sheet.py <folder> [--cols 3] [--width 640] [--out sheet.png] [--match substring]
"""
import argparse
import os

from PIL import Image, ImageDraw


def make(folder, cols=3, width=640, out=None, match=None, files=None):
    names = files or sorted(f for f in os.listdir(folder) if f.lower().endswith(".png") and not f.startswith("_sheet"))
    if match:
        names = [n for n in names if match in n]
    if not names:
        raise SystemExit("no images in %s" % folder)
    ims = []
    for n in names:
        im = Image.open(os.path.join(folder, n)).convert("RGB")
        h = int(im.height * width / im.width)
        im = im.resize((width, h), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        label = os.path.splitext(n)[0]
        d.rectangle([0, 0, 9 * len(label) + 12, 20], fill=(0, 0, 0))
        d.text((6, 4), label, fill=(255, 230, 120))
        ims.append(im)
    rows = (len(ims) + cols - 1) // cols
    ch = max(i.height for i in ims)
    sheet = Image.new("RGB", (cols * width, rows * ch), (20, 20, 20))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % cols) * width, (i // cols) * ch))
    out = out or os.path.join(folder, "_sheet.png")
    sheet.save(out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--cols", type=int, default=3)
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--out")
    ap.add_argument("--match")
    a = ap.parse_args()
    print(make(a.folder, a.cols, a.width, a.out, a.match))

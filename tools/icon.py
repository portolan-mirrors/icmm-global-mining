#!/usr/bin/env python3
"""Draw the catalog icon as a 64 px PNG: a pickaxe on a map pin.

Drawn for this mirror; it is not an ICMM logo. stac-js rejects SVG icons,
hence PNG.

    python3 tools/icon.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "catalog" / "_assets" / "icon.png"
S = 256  # drawn at 4x, saved at 64 px
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=48, fill=255)
img.paste(Image.new("RGBA", (S, S), "#3b2f2a"), (0, 0), mask)
d = ImageDraw.Draw(img)
# The pin: a disc with a point below it.
cx, cy, r = S // 2, 108, 84
d.polygon([(cx - 60, cy + 56), (cx + 60, cy + 56), (cx, 240)], fill="#e6ab02")
d.ellipse([cx - r, cy - r, cx + r, cy + r], fill="#e6ab02")
# The pickaxe: a handle from lower left to upper right, and a curved head
# across its top end, both dark on the pin.
d.line([(cx - 44, cy + 48), (cx + 22, cy - 18)], fill="#3b2f2a", width=20)
d.arc([cx - 70, cy - 62, cx + 70, cy + 78], start=215, end=325, fill="#3b2f2a", width=26)
out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
out.paste(img, (0, 0), mask)
OUT.parent.mkdir(parents=True, exist_ok=True)
out.resize((64, 64), Image.LANCZOS).save(OUT)
print(OUT)

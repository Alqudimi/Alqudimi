"""Regenerate hero portrait + avatar from a background-removed photo.

Put your portrait (square, transparent background, e.g. from photoroom.com)
at tools/source/photo.png, then run:  python3 tools/prep_photo.py
"""
import os
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "source")

im = Image.open(f"{SRC}/photo.png").convert("RGBA")
print("source size:", im.size)

# hero portrait: full cutout, 470 px wide (matches build.py hero)
hero = im.resize((560, 560), Image.LANCZOS)
hero.save(f"{SRC}/hero-portrait.webp", "WEBP", quality=85, method=6)

# avatar: keep the well-framed full square, trim any solid floor strip at the bottom
# (the SVG clips it into a circle; eyes land around the upper third)
w, h = im.size
cut = min(h, round(w * 0.94))          # trim ~6% bottom for a black floor strip
face = im.crop((0, 0, w, cut))
face = face.resize((640, round(640 * cut / w)), Image.LANCZOS)
face.save(f"{SRC}/avatar.webp", "WEBP", quality=88, method=6)

print("wrote hero-portrait.webp + avatar.webp — now run tools/build.py")

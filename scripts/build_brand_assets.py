"""Build the SpeS mark from one geometry: SVG, PNG and multi-size ICO.

SpeS v2 (18 Dec 2026): two ellipses crossing at ±40° around a small core (the mark designed by
Fides, design/brand/orbit.svg @ ab5ce2c), in the Kâğıt colours: terracotta rings and an ink core
on a paper tile, so the taskbar and window icon read on light and dark Windows themes. All geometry lives here so the window icon,
packaged PNGs, the Android launcher and the SVG never drift apart. ``ui/app/shell.py`` holds
the same 48-unit geometry for the theme-aware in-app mark; tests keep them identical.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
VIEW = 256
# The night tile: a rounded square (corner radius 64 of 256).
TILE = (12.0, 12.0, 244.0, 244.0)
TILE_RADIUS = 64.0
TILE_TONE = "#f6f1e7"
# The mark in its own 48-unit box (orbit.svg), placed in the middle of the tile.
MARK_VIEW = 48.0
MARK_CENTER = 24.0
RX, RY, ANGLE = 22.4, 10.4, 40.0
STROKE = 5.3
CORE_R = 4.25
RING_TONE = "#b4532a"
CORE_TONE = "#1d1a16"
MARK_BOX = (30.0, 30.0, 226.0, 226.0)   # where the 48-unit mark sits on the tile
STEPS = 96


def _rounded_rect(box, radius, steps=12):
    x0, y0, x1, y1 = box
    corners = ((x1 - radius, y0 + radius, -90), (x1 - radius, y1 - radius, 0),
               (x0 + radius, y1 - radius, 90), (x0 + radius, y0 + radius, 180))
    points = []
    for cx, cy, start in corners:
        for k in range(steps + 1):
            a = math.radians(start + 90 * k / steps)
            points.append((round(cx + radius * math.cos(a), 2), round(cy + radius * math.sin(a), 2)))
    return tuple(points)


def _scale():
    x0, y0, x1, _ = MARK_BOX
    return (x1 - x0) / MARK_VIEW, x0, y0


def _ellipse(rx, ry, angle):
    """An ellipse outline in tile units, rotated about the mark centre."""
    s, ox, oy = _scale()
    c, t = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    points = []
    for k in range(STEPS):
        u = 2 * math.pi * k / STEPS
        x, y = rx * math.cos(u), ry * math.sin(u)
        points.append((round(ox + (MARK_CENTER + x * c - y * t) * s, 3), round(oy + (MARK_CENTER + x * t + y * c) * s, 3)))
    return points


def rings():
    """Outer and inner outlines of each stroked ellipse (the stroke straddles the path)."""
    half = STROKE / 2
    return [(_ellipse(RX + half, RY + half, a), _ellipse(RX - half, RY - half, a)) for a in (ANGLE, -ANGLE)]


def svg():
    s, ox, oy = _scale()
    tile = " ".join(f"{x:.2f},{y:.2f}" for x, y in _rounded_rect(TILE, TILE_RADIUS))
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {VIEW} {VIEW}" role="img" aria-label="SpeS">',
        f'<polygon points="{tile}" fill="{TILE_TONE}"/>',
        f'<g transform="translate({ox:g} {oy:g}) scale({s:g})" fill="none">',
        f'<g stroke="{RING_TONE}" stroke-width="{STROKE:g}">',
        f'<ellipse cx="{MARK_CENTER:g}" cy="{MARK_CENTER:g}" rx="{RX:g}" ry="{RY:g}" transform="rotate({ANGLE:g} {MARK_CENTER:g} {MARK_CENTER:g})"/>',
        f'<ellipse cx="{MARK_CENTER:g}" cy="{MARK_CENTER:g}" rx="{RX:g}" ry="{RY:g}" transform="rotate({-ANGLE:g} {MARK_CENTER:g} {MARK_CENTER:g})"/>',
        '</g>',
        f'<circle cx="{MARK_CENTER:g}" cy="{MARK_CENTER:g}" r="{CORE_R:g}" fill="{CORE_TONE}"/>',
        '</g>', '</svg>', ''])


def _hex(tone):
    return tuple(int(tone[i:i + 2], 16) for i in (1, 3, 5))


def render(size):
    scale = 8
    canvas = size * scale
    factor = canvas / VIEW
    scaled = lambda polygon: [(x * factor, y * factor) for x, y in polygon]
    image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.polygon(scaled(_rounded_rect(TILE, TILE_RADIUS)), fill=TILE_TONE)
    ring = Image.new("L", (canvas, canvas), 0)
    ring_draw = ImageDraw.Draw(ring)
    for outer, inner in rings():
        band = Image.new("L", (canvas, canvas), 0)
        band_draw = ImageDraw.Draw(band)
        band_draw.polygon(scaled(outer), fill=255)
        band_draw.polygon(scaled(inner), fill=0)
        ring.paste(255, (0, 0), band)
    del ring_draw
    image.paste(Image.new("RGBA", (canvas, canvas), _hex(RING_TONE) + (255,)), (0, 0), ring)
    s, ox, oy = _scale()
    cx, cy, r = (ox + MARK_CENTER * s) * factor, (oy + MARK_CENTER * s) * factor, CORE_R * s * factor
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=CORE_TONE)
    return image.resize((size, size), Image.Resampling.BOX if size < 64 else Image.Resampling.LANCZOS)


def android_vector():
    """The launcher foreground for Android (108dp viewport, mark in the 72dp safe zone)."""
    s, ox, oy = _scale()
    path = lambda polygon: "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in polygon) + " Z"
    ellipse = (f"M{MARK_CENTER - RX:g},{MARK_CENTER:g} a{RX:g},{RY:g} 0 1,0 {2 * RX:g},0 "
               f"a{RX:g},{RY:g} 0 1,0 {-2 * RX:g},0")
    groups = "".join(
        f'    <group android:translateX="{ox:g}" android:translateY="{oy:g}" android:scaleX="{s:g}" android:scaleY="{s:g}">\n'
        f'      <group android:pivotX="{MARK_CENTER:g}" android:pivotY="{MARK_CENTER:g}" android:rotation="{a:g}">\n'
        f'        <path android:strokeColor="{RING_TONE}" android:strokeWidth="{STROKE:g}" android:pathData="{ellipse}"/>\n'
        '      </group>\n    </group>\n' for a in (ANGLE, -ANGLE))
    core = (f"M{MARK_CENTER - CORE_R:g},{MARK_CENTER:g} a{CORE_R:g},{CORE_R:g} 0 1,0 {2 * CORE_R:g},0 "
            f"a{CORE_R:g},{CORE_R:g} 0 1,0 {-2 * CORE_R:g},0")
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
            '    android:width="108dp" android:height="108dp"\n'
            '    android:viewportWidth="384" android:viewportHeight="384">\n'
            '  <group android:translateX="64" android:translateY="64">\n'
            f'    <path android:fillColor="{TILE_TONE}" android:pathData="{path(_rounded_rect(TILE, TILE_RADIUS))}"/>\n'
            + groups +
            f'    <group android:translateX="{ox:g}" android:translateY="{oy:g}" android:scaleX="{s:g}" android:scaleY="{s:g}">\n'
            f'      <path android:fillColor="{CORE_TONE}" android:pathData="{core}"/>\n'
            '    </group>\n  </group>\n</vector>\n')


def build(target):
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    (target / "spes-mark.svg").write_text(svg(), encoding="utf-8", newline="\n")
    frames = {size: render(size) for size in ICO_SIZES}
    render(1024).save(target / "spes-mark.png", optimize=True)
    frames[48].save(target / "spes-mark-48.png", optimize=True)
    # Pillow scales one image unless given exact frames; every size is drawn from the geometry.
    frames[256].save(target / "spes-mark.ico", format="ICO", sizes=[(s, s) for s in ICO_SIZES],
                     append_images=[frames[s] for s in ICO_SIZES if s != 256])
    digest = lambda name: hashlib.sha256((target / name).read_bytes()).hexdigest()
    manifest = {"source": "scripts/build_brand_assets.py", "sizes": [[s, s] for s in ICO_SIZES],
                "svg_sha256": digest("spes-mark.svg"), "png_sha256": digest("spes-mark.png"),
                "ico_sha256": digest("spes-mark.ico")}
    (target / "brand-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=Path, default=ROOT / "assets/branding")
    parser.add_argument("--android", type=Path, default=None,
                        help="also write the Android launcher foreground vector here")
    args = parser.parse_args()
    print(json.dumps(build(args.target), indent=2))
    if args.android:
        args.android.write_text(android_vector(), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

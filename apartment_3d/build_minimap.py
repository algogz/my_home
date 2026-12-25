#!/usr/bin/env python3
"""Build the dark, legible minimap used by the 3D survey app.

Source: the ceiling-removed orthographic render of the recovered mesh.
Coordinates in house_meta.json use footprint (x, z) with a 13.8 x 11.5 m frame.
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / "reconstruction" / "renders" / "cutaway_top.png"
OUT = ROOT / "assets" / "minimap.png"
META = ROOT / "assets" / "house_meta.json"
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

WIDTH, HEIGHT = 1200, 1000
FRAME_W, FRAME_H = 13.8, 11.5


def project(x: float, z: float) -> tuple[float, float]:
    return ((x / FRAME_W + 0.5) * WIDTH, (z / FRAME_H + 0.5) * HEIGHT)


def main() -> None:
    meta = json.loads(META.read_text())
    rooms = meta["rooms"]
    viewpoints = meta["viewpoints"]

    image = Image.open(SOURCE).convert("RGB").resize((WIDTH, HEIGHT), Image.LANCZOS)
    image = ImageEnhance.Brightness(image).enhance(0.58)
    image = ImageEnhance.Contrast(image).enhance(1.08)
    image = ImageEnhance.Color(image).enhance(1.12)
    r, g, b = image.split()
    r = r.point(lambda v: int(v * 0.68))
    g = g.point(lambda v: int(v * 0.82))
    b = b.point(lambda v: int(v * 0.88))
    image = Image.merge("RGB", (r, g, b))
    tint = Image.new("RGB", image.size, (7, 15, 18))
    image = Image.blend(image, tint, 0.30)
    image = image.filter(ImageFilter.UnsharpMask(radius=1.4, percent=65, threshold=3))

    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    cyan = (123, 211, 232)
    ink = (240, 238, 229)

    for room in rooms:
        pts = [project(x, z) for x, z in room["points"]]
        draw.polygon(pts, fill=(123, 211, 232, 20))
        draw.line(pts + [pts[0]], fill=(*cyan, 205), width=3, joint="curve")

    font_room = ImageFont.truetype(FONT_BOLD, 46)
    font_small = ImageFont.truetype(FONT_BOLD, 30)

    # Nudge labels away from capture points that sit near a room centroid.
    label_offsets = {
        "Zone D": (0, -70),
        "Zone C": (0, -68),
        "Zone B": (48, -50),
        "Zone I": (-44, -36),
    }
    for room in rooms:
        label = room["label"]
        text = "BAL" if label == "Balcony" else label.replace("Zone ", "")
        font = font_small if text == "BAL" else font_room
        cx, cy = project(room["center"][0], room["center"][1])
        ox, oy = label_offsets.get(label, (0, 0))
        cx += ox
        cy += oy
        box = draw.textbbox((0, 0), text, font=font)
        tw, th = box[2] - box[0], box[3] - box[1]
        pad_x, pad_y = (12, 6) if text == "BAL" else (15, 8)
        rect = (
            cx - tw / 2 - pad_x,
            cy - th / 2 - pad_y - box[1],
            cx + tw / 2 + pad_x,
            cy + th / 2 + pad_y - box[1],
        )
        # Keep the label inside the drawing frame.
        dx = 0
        if rect[0] < 8:
            dx = 8 - rect[0]
        elif rect[2] > WIDTH - 8:
            dx = WIDTH - 8 - rect[2]
        if dx:
            cx += dx
            rect = (rect[0] + dx, rect[1], rect[2] + dx, rect[3])
        draw.rounded_rectangle(rect, radius=9, fill=(8, 16, 19, 218), outline=(*cyan, 175), width=2)
        draw.text((cx - tw / 2, cy - th / 2 - box[1]), text, font=font, fill=(*ink, 255))

    for vp in viewpoints:
        x, y, z = vp["position"]
        u, v = project(x, z)
        draw.ellipse((u - 10, v - 10, u + 10, v + 10), fill=(7, 15, 18, 170))
        draw.ellipse((u - 6.5, v - 6.5, u + 6.5, v + 6.5), fill=(*ink, 245), outline=(10, 20, 24, 255), width=2)

    # Small scale bar for the 3D frame.
    bar_m = 2.0
    bar_px = bar_m / FRAME_W * WIDTH
    x0, y0 = 44, HEIGHT - 50
    draw.line([(x0, y0), (x0 + bar_px, y0)], fill=(*ink, 220), width=5)
    draw.line([(x0, y0 - 10), (x0, y0 + 10)], fill=(*ink, 220), width=3)
    draw.line([(x0 + bar_px, y0 - 10), (x0 + bar_px, y0 + 10)], fill=(*ink, 220), width=3)
    font_scale = ImageFont.truetype(FONT_BOLD, 24)
    draw.text((x0 + bar_px + 14, y0 - 17), "2 m", font=font_scale, fill=(*ink, 215))

    out = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    out = out.resize((WIDTH, HEIGHT), Image.LANCZOS)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.save(OUT, optimize=True)
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()

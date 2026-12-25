#!/usr/bin/env python3
"""Annotate the orthographic renders with room outlines, room names and 18 VR points."""
import json
import pathlib

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent
FONT = "/System/Library/Fonts/STHeiti Medium.ttc"
W, H = 1800, 1500
ORTHO_W = 13.8
ORTHO_H = ORTHO_W * H / W


def world_to_px(x, y):
    return ((x / ORTHO_W + 0.5) * W, (0.5 - y / ORTHO_H) * H)


def font(size):
    return ImageFont.truetype(FONT, size, index=0)


def pill(draw, cx, cy, text, fnt, pad_x=13, pad_y=7):
    bb = draw.textbbox((0, 0), text, font=fnt)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x0, y0 = cx - tw / 2 - pad_x, cy - th / 2 - pad_y
    x1, y1 = cx + tw / 2 + pad_x, cy + th / 2 + pad_y
    draw.rounded_rectangle((x0, y0, x1, y1), radius=10, fill=(8, 18, 34, 205))
    draw.text((cx - tw / 2 - bb[0], cy - th / 2 - bb[1]), text, font=fnt, fill=(255, 255, 255, 255))


def annotate(base_path, out_path, title, subtitle):
    base = Image.open(base_path).convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    w1 = json.loads(json.load(open(ROOT / "work1.json", encoding="utf-8"))["data"])
    w2 = json.loads(json.load(open(ROOT / "work2.json", encoding="utf-8"))["data"])

    # room outlines
    rooms = []
    for fi in w2["computed_data"]["floor_datas"]:
        rooms.extend(fi["rooms"])
    for room in rooms:
        pts = [
            world_to_px((p["x"] - 37500.0) / 1000.0, (p["y"] - 37500.0) / 1000.0)
            for p in room["path"]
        ]
        draw.line(pts + [pts[0]], fill=(0, 220, 255, 170), width=3, joint="curve")

    # label positions in Blender world coordinates (meter)
    label_pos = {
        "其他A": (3.65, -2.55),
        "其他B": (-3.2, -2.55),
        "其他C": (-1.55, -0.6),
        "其他D": (-4.1, 1.35),
        "其他E": (-0.43, -1.55),
        "其他F": (1.85, 0.55),
        "其他G": (-2.6, 1.25),
        "其他H": (2.4, 2.0),
        "其他I": (-0.9, -3.25),
        "阳台": (5.29, 3.55),
    }
    label_font = font(28)
    for room in rooms:
        name = room["name"]
        short = "阳台" if name == "阳台" else name.replace("其他", "") + " 区"
        px, py = world_to_px(*label_pos.get(name, (0, 0)))
        pill(draw, px, py, short, label_font)

    # 18 observer viewpoints
    point_font = font(19)
    for i, obs in enumerate(w1["observers"]):
        x, y_vert, z = obs["position"]
        px, py = world_to_px(x, -z)
        r = 15
        draw.ellipse((px - r, py - r, px + r, py + r), fill=(24, 104, 255, 245), outline=(255, 255, 255, 255), width=3)
        text = str(i + 1)
        bb = draw.textbbox((0, 0), text, font=point_font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        draw.text((px - tw / 2 - bb[0], py - th / 2 - bb[1]), text, font=point_font, fill=(255, 255, 255, 255))

    # title / subtitles on black border
    title_font = font(34)
    sub_font = font(21)
    draw.text((45, 28), title, font=title_font, fill=(255, 255, 255, 245))
    draw.text((47, 76), subtitle, font=sub_font, fill=(200, 210, 225, 235))

    # legend at top-right
    legend = "蓝圈 1–18：VR 全景拍摄点（Pano01–Pano18）\n青线：分区边界　底图：实景三维模型（切除天花）"
    lf = font(21)
    lines = legend.split("\n")
    maxw = max(draw.textbbox((0, 0), ln, font=lf)[2] for ln in lines)
    lx1 = W - 35
    lx0 = lx1 - maxw - 26
    draw.rounded_rectangle((lx0, 22, lx1, 104), radius=12, fill=(8, 18, 34, 200))
    for j, ln in enumerate(lines):
        draw.text((lx0 + 13, 32 + j * 31), ln, font=lf, fill=(225, 235, 248, 245))

    out = Image.alpha_composite(base, overlay).convert("RGB")
    out.save(out_path, quality=95)
    print("saved", out_path)


def main():
    annotate(
        ROOT / "renders" / "cutaway_top.png",
        ROOT / "renders" / "floorplan_annotated.png",
        "全屋实景三维 · 户型俯视图（切除天花）",
        "A–I 区：功能分区（原 VR 数据标注“其他A–I”）；阳台；红/蓝管线为现场实拍纹理",
    )
    annotate(
        ROOT / "renders" / "ceiling_plan.png",
        ROOT / "renders" / "ceiling_plan_annotated.png",
        "全屋实景三维 · 天花顶面俯视图",
        "仅保留天花三角面，用于查看天花上的管线 / 接线盒走位",
    )


if __name__ == "__main__":
    main()

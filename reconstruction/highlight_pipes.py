#!/usr/bin/env python3
"""Color-extract red/blue conduit pixels from the cutaway plan and dim the rest."""
import pathlib

import numpy as np
from PIL import Image, ImageFilter

import annotate_floorplan as af

ROOT = pathlib.Path(__file__).resolve().parent


def main():
    img = Image.open(ROOT / "renders" / "cutaway_top.png").convert("RGB")
    arr = np.asarray(img, dtype=np.float32) / 255.0
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    mx = arr.max(axis=2)
    mn = arr.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / (mx + 1e-6), 0.0)
    # hue in turns
    delta = mx - mn + 1e-6
    hue = np.zeros_like(mx)
    m = (mx == r)
    hue[m] = ((g[m] - b[m]) / delta[m]) % 6
    m = (mx == g)
    hue[m] = (b[m] - r[m]) / delta[m] + 2
    m = (mx == b)
    hue[m] = (r[m] - g[m]) / delta[m] + 4
    hue = hue / 6.0

    red = (((hue < 0.055) | (hue > 0.945)) & (sat > 0.34) & (mx > 0.25))
    blue = ((hue > 0.52) & (hue < 0.72) & (sat > 0.30) & (mx > 0.20))

    gray = (0.299 * r + 0.587 * g + 0.114 * b)
    dim = np.clip(gray * 0.24 + 0.02, 0, 1)
    out = np.stack([dim, dim, dim], axis=-1)
    # tint visible pipe pixels and add a soft glow
    out[red] = np.array([1.0, 0.22, 0.12])
    out[blue] = np.array([0.15, 0.45, 1.0])
    base = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGB")
    glow_src = Image.fromarray(
        (np.stack([
            np.where(red, 255, 0),
            np.where(blue, 170, 0),
            np.where(blue, 255, np.where(red, 60, 0)),
        ], axis=-1)).astype(np.uint8), "RGB")
    glow = glow_src.filter(ImageFilter.GaussianBlur(5))
    result = Image.blend(base, Image.composite(glow, base, glow.convert("L").point(lambda v: 80 if v > 8 else 0)), 0.55)
    result.save(ROOT / "renders" / "pipes_highlight_base.png")

    af.annotate(
        ROOT / "renders" / "pipes_highlight_base.png",
        ROOT / "renders" / "pipes_highlight_annotated.png",
        "全屋实景三维 · 红/蓝线管走向增强图",
        "按实拍纹理颜色提取（红/蓝色为现场红/蓝线管）；灰底为模型实景压暗",
    )


if __name__ == "__main__":
    main()

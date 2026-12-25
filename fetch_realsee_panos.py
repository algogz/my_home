#!/usr/bin/env python3
"""Download a Realsee/iKongJian VR tour and stitch every point's cube map
faces into a single equirectangular 360 panorama JPEG.

Usage:
    python3 fetch_realsee_panos.py PK01347055 vr_360
"""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

API_URL = "https://gateway.ikongjian.com/rsvr-api/api/v1/rs_vr/work_json?pkgNo={pkg_no}&type={type_no}"

FACE_KEYS = {
    "r": "right",
    "l": "left",
    "u": "up",
    "d": "down",
    "f": "front",
    "b": "back",
}


def fetch_json(pkg_no, type_no):
    url = API_URL.format(pkg_no=pkg_no, type_no=type_no)
    out = subprocess.check_output(["curl", "-s", url])
    payload = json.loads(out)
    return json.loads(payload["data"])


def curl_download(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    subprocess.check_call(["curl", "-s", "--fail", url, "-o", path])


def stitch_equirect(face_paths, width=4096):
    height = width // 2
    faces = {
        key: np.asarray(Image.open(face_paths[key]).convert("RGB"))
        for key in FACE_KEYS
    }

    u = (np.arange(width) + 0.5) / width
    v = (np.arange(height) + 0.5) / height
    lon = (u - 0.5) * 2 * np.pi
    lat = (0.5 - v) * np.pi
    lon, lat = np.meshgrid(lon, lat)
    # Looking at +Z (lon=0), screen right is -X in a right-handed Y-up frame.
    # Using -sin(lon) keeps the equirectangular output unmirrored.
    x = -np.cos(lat) * np.sin(lon)
    y = np.sin(lat)
    z = np.cos(lat) * np.cos(lon)

    absx, absy, absz = np.abs(x), np.abs(y), np.abs(z)
    out = np.zeros((height, width, 3), dtype=np.uint8)

    def remap(face, us, vs):
        img = faces[face]
        s = img.shape[0]
        px = np.clip(((us + 1) / 2 * (s - 1)).astype(np.int32), 0, s - 1)
        py = np.clip(((1 - (vs + 1) / 2) * (s - 1)).astype(np.int32), 0, s - 1)
        return img[py, px]

    conditions = {
        "r": (absx >= absy) & (absx >= absz) & (x < 0),
        "l": (absx >= absy) & (absx >= absz) & (x > 0),
        "u": (absy > absx) & (absy >= absz) & (y > 0),
        "d": (absy > absx) & (absy >= absz) & (y < 0),
        "f": (absz > absx) & (absz > absy) & (z > 0),
        "b": (absz > absx) & (absz > absy) & (z < 0),
    }

    for key, mask in conditions.items():
        if key == "r":
            val = remap("r", (-z / absx)[mask], (y / absx)[mask])
        elif key == "l":
            val = remap("l", (z / absx)[mask], (y / absx)[mask])
        elif key == "u":
            val = remap("u", (-x / absy)[mask], (-z / absy)[mask])
        elif key == "d":
            val = remap("d", (-x / absy)[mask], (z / absy)[mask])
        elif key == "f":
            val = remap("f", (-x / absz)[mask], (y / absz)[mask])
        else:
            val = remap("b", (x / absz)[mask], (y / absz)[mask])
        out[mask] = val

    return Image.fromarray(out)


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 fetch_realsee_panos.py <pkgNo> [output_dir]")
        sys.exit(1)

    pkg_no = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else f"vr_360_{pkg_no}"
    faces_dir = os.path.join(out_dir, "_faces")
    os.makedirs(faces_dir, exist_ok=True)

    work = fetch_json(pkg_no, 1)
    layout = fetch_json(pkg_no, 2)
    base_url = work["base_url"]
    panoramas = work["panorama"]["list"]

    # Map observer index -> room name from the floor plan when available.
    observer_rooms = {}
    try:
        for floor in layout.get("computed_data", {}).get("floor_datas", []):
            for room in floor.get("rooms", []):
                for idx in room.get("observer_indexs", []):
                    observer_rooms[idx] = room.get("name")
    except Exception:
        pass

    jobs = []
    for pano in panoramas:
        idx = pano["index"]
        for short, key in FACE_KEYS.items():
            url = base_url + pano[key]
            path = os.path.join(faces_dir, f"{idx:02d}_{short}.jpg")
            jobs.append((url, path))

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda job: curl_download(*job), jobs))

    manifest = []
    for pano in panoramas:
        idx = pano["index"]
        faces = {
            short: os.path.join(faces_dir, f"{idx:02d}_{short}.jpg")
            for short in FACE_KEYS
        }
        img = stitch_equirect(faces, width=4096)
        filename = f"pano_{idx + 1:02d}.jpg"
        out_path = os.path.join(out_dir, filename)
        img.save(out_path, quality=92, subsampling=0)
        manifest.append(
            {
                "index": idx,
                "file": filename,
                "room": observer_rooms.get(idx),
                "position": work["observers"][idx].get("position"),
            }
        )
        print(f"saved {out_path} ({os.path.getsize(out_path) / 1024 / 1024:.1f} MB)")

    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "pkg_no": pkg_no,
                "title": work.get("title"),
                "panorama_count": len(panoramas),
                "panoramas": manifest,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(f"done: {len(panoramas)} panoramas in {out_dir}")


if __name__ == "__main__":
    main()

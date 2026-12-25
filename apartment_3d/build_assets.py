#!/usr/bin/env python3
"""Build house_meta.json and copy UI image assets from the reconstruction data."""
import json
import pathlib

from PIL import Image

APP = pathlib.Path(__file__).resolve().parent
ROOT = APP.parent
REC = ROOT / "reconstruction"


def rot(q, v):
    """Rotate vector v by quaternion q=(w,x,y,z)."""
    w, x, y, z = q
    vx, vy, vz = v
    ix = w * vx + y * vz - z * vy
    iy = w * vy + z * vx - x * vz
    iz = w * vz + x * vy - y * vx
    iw = -x * vx - y * vy - z * vz
    return [
        ix * w + iw * -x + iy * -z - iz * -y,
        iy * w + iw * -y + iz * -x - ix * -z,
        iz * w + iw * -z + ix * -y - iy * -x,
    ]


def short_label(name):
    if name == "阳台":
        return "Balcony"
    return "Zone " + name.replace("其他", "")


def main():
    w1 = json.loads(json.loads((REC / "work1.json").read_text())["data"])
    w2 = json.loads(json.loads((REC / "work2.json").read_text())["data"])

    rooms = []
    obs_room = {}
    for fd in w2["computed_data"]["floor_datas"]:
        for room in fd["rooms"]:
            pts = [
                [(p["x"] - 37500.0) / 1000.0, -(p["y"] - 37500.0) / 1000.0]
                for p in room["path"]
            ]
            cx = sum(p[0] for p in pts) / len(pts)
            cz = sum(p[1] for p in pts) / len(pts)
            rooms.append(
                {
                    "name": room["name"],
                    "label": short_label(room["name"]),
                    "points": [[round(x, 4), round(z, 4)] for x, z in pts],
                    "center": [round(cx, 4), round(cz, 4)],
                }
            )
            for idx in room.get("observer_indexs", []):
                obs_room[idx] = room["name"]

    viewpoints = []
    for i, obs in enumerate(w1["observers"]):
        qd = obs["quaternion"]
        fwd = rot([qd["w"], qd["x"], qd["y"], qd["z"]], [0.0, 0.0, 1.0])
        p = obs["position"]
        room = obs_room.get(i, "")
        rev = i + 1
        viewpoints.append(
            {
                "id": rev,
                "file": f"pano_{rev:02d}.jpg",
                "thumb": f"thumbs/pano_{rev:02d}.jpg",
                "room": room,
                "label": short_label(room) if room else f"点位 {rev}",
                "position": [round(p[0], 4), round(p[1], 4), round(p[2], 4)],
                "forward": [round(v, 4) for v in fwd],
            }
        )

    meta = {
        "project": "PK01347055",
        "bounds": {"x": [-5.96, 5.96], "y": [-1.65, 1.33], "z": [-4.85, 4.99]},
        "ortho": {"width": 13.8, "height": 11.5},
        "panoBase": "./assets/panos/",
        "rooms": rooms,
        "viewpoints": viewpoints,
    }
    (APP / "assets" / "house_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # floorplan image for minimap (full 1800x1500 frame; coordinates stay linear)
    im = Image.open(REC / "renders" / "floorplan_annotated.png").convert("RGB")
    im.resize((1400, 1167), Image.LANCZOS).save(
        APP / "assets" / "floorplan.png", optimize=True
    )
    print("wrote house_meta.json, floorplan.png")


if __name__ == "__main__":
    main()

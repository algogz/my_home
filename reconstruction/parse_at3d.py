#!/usr/bin/env python3
"""Decode Reelse .at3d (LZMA-compressed protobuf-like container) into numpy arrays.

Outputs reconstruction/mesh_data.npz with, for each chunk i:
  pos_i (N,3) float32 in source coordinates (x, z, y_up)
  uv_i  (N,2) float32
  idx_i (T*3,) uint32
plus texture names.
"""
import json
import lzma
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent


def read_varint(buf, i):
    value = 0
    shift = 0
    while True:
        byte = buf[i]
        i += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, i
        shift += 7


def read_fields(buf, start, end):
    i = start
    out = []
    while i < end:
        tag = buf[i]
        i += 1
        wire = tag & 7
        field = tag >> 3
        if wire == 2:
            length, i = read_varint(buf, i)
            out.append((field, "bytes", i, length))
            i += length
        elif wire == 0:
            value, i = read_varint(buf, i)
            out.append((field, "varint", value))
        elif wire == 5:
            out.append((field, "fixed32", buf[i:i + 4]))
            i += 4
        elif wire == 1:
            out.append((field, "fixed64", buf[i:i + 8]))
            i += 8
        else:
            raise ValueError(f"unsupported protobuf wire type {wire} at {i - 1}")
    if i != end:
        raise ValueError(f"field parse overran: {i} != {end}")
    return out


def decode_at3d(path):
    raw_file = pathlib.Path(path).read_bytes()
    assert raw_file[:4] == b"\x01\x00\x00\x00", "unexpected at3d version"
    compressed_len = int.from_bytes(raw_file[4:8], "little")
    assert compressed_len == len(raw_file) - 8, (compressed_len, len(raw_file) - 8)
    raw = lzma.decompress(raw_file[8:])

    top = read_fields(raw, 0, len(raw))
    chunks = []
    for item in top:
        if len(item) != 4:
            continue
        field, kind, start, length = item
        if field != 1 or kind != "bytes":
            continue
        meta = read_fields(raw, start, start + length)
        geom = read_fields(raw, meta[0][2], meta[0][2] + meta[0][3])

        def payload_bytes(item):
            _, _, p, l = item
            return raw[p:p + l]

        pos = np.frombuffer(payload_bytes(geom[0]), dtype="<f4").reshape(-1, 3).copy()
        uv = np.frombuffer(payload_bytes(geom[1]), dtype="<f4").reshape(-1, 2).copy()
        flags = np.frombuffer(payload_bytes(geom[2]), dtype=np.uint8).copy()

        index_item = meta[1]
        nested = read_fields(raw, index_item[2], index_item[2] + index_item[3])
        ip, il = nested[0][2], nested[0][3]
        idx = []
        q = ip
        end = ip + il
        while q < end:
            v, q = read_varint(raw, q)
            idx.append(v)
        idx = np.asarray(idx, dtype=np.uint32)

        name = raw[meta[2][2]:meta[2][2] + meta[2][3]].decode("utf-8", "replace")
        texture = raw[meta[3][2]:meta[3][2] + meta[3][3]].decode("utf-8", "replace")
        chunks.append(dict(pos=pos, uv=uv, flags=flags, idx=idx, name=name, texture=texture))

    return chunks


def main():
    src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "model.at3d"
    chunks = decode_at3d(src)
    out = {}
    summary = []
    for i, c in enumerate(chunks):
        out[f"pos_{i}"] = c["pos"]
        out[f"uv_{i}"] = c["uv"]
        out[f"flags_{i}"] = c["flags"]
        out[f"idx_{i}"] = c["idx"]
        out[f"texture_{i}"] = np.array(c["texture"])
        summary.append({
            "index": i,
            "name": c["name"],
            "texture": c["texture"],
            "vertices": int(len(c["pos"])),
            "triangles": int(len(c["idx"]) // 3),
            "bbox_min": c["pos"].min(axis=0).round(4).tolist(),
            "bbox_max": c["pos"].max(axis=0).round(4).tolist(),
        })
    np.savez_compressed(ROOT / "mesh_data.npz", **out)
    (ROOT / "mesh_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("total vertices:", sum(s["vertices"] for s in summary))
    print("total triangles:", sum(s["triangles"] for s in summary))


if __name__ == "__main__":
    main()

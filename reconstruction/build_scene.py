#!/usr/bin/env python3
"""Build the reconstructed apartment scene in Blender from decoded .at3d mesh.

Run: /Applications/Blender.app/Contents/MacOS/Blender --background --python build_scene.py

The .blend contains three scenes:
  01_Cutaway_Overview   - ceiling removed, top-down and isometric overview cameras
  02_Interior_Full_360  - complete mesh with ceilings, 18 pano cameras and room cameras
  03_Ceiling_Pipes_Plan - ceiling triangles only, orthographic plan for pipe routing

Source .at3d mesh coordinates are already Blender-like: (X=world_x, Y=-world_z, Z=up).
"""
import json
import math
import os
import pathlib
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

ROOT = pathlib.Path(__file__).resolve().parent
BLEND_OUT = ROOT / "home_reconstruction.blend"


def canonical_to_blender(v):
    """(world_x, world_y, world_z) -> Blender (X, Y, Z)."""
    return Vector((v[0], -v[2], v[1]))


def configure_scene(scene, world, camera, res_x, res_y):
    scene.unit_settings.system = "METRIC"
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.world = world
    scene.camera = camera


def make_world():
    world = bpy.data.worlds.new("World_Dark")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bg.inputs["Strength"].default_value = 0.0
    return world


def make_material(name, image_path):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = False
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    tex = nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(image_path))
    img.colorspace_settings.name = "sRGB"
    tex.image = img
    tex.interpolation = "Cubic"
    tex.extension = "EXTEND"
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.0
    if "Emission Color" in bsdf.inputs:
        links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.0
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_filtered_mesh(data, i, face_mask, name, source_obj, collection):
    """Create a mesh containing only triangles where face_mask is True."""
    pos = data[f"pos_{i}"]
    uv = data[f"uv_{i}"]
    idx = data[f"idx_{i}"].reshape(-1, 3)
    face_verts = idx[face_mask]
    used = np.unique(face_verts)
    remap = -np.ones(len(pos), dtype=np.int32)
    remap[used] = np.arange(len(used), dtype=np.int32)
    new_idx = remap[face_verts]
    coords = pos[used]

    mesh = bpy.data.meshes.new(f"{name}_mesh")
    mesh.from_pydata(coords.tolist(), [], new_idx.tolist())
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    uv_layer = mesh.uv_layers.new(name="UVMap")
    loop_verts = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", loop_verts)
    uvs = uv[used][loop_verts].copy()
    uv_layer.data.foreach_set("uv", uvs.ravel())
    for mat in source_obj.data.materials:
        mesh.materials.append(mat)
    for poly in mesh.polygons:
        poly.use_smooth = False
    return obj


def ceiling_mask(data, i):
    pos = data[f"pos_{i}"]
    idx = data[f"idx_{i}"].reshape(-1, 3)
    tri = pos[idx]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(n, axis=1)
    nz = n[:, 2] / (area + 1e-12)
    cen_z = tri[:, :, 2].mean(axis=1)
    min_z = tri[:, :, 2].min(axis=1)
    return (np.abs(nz) > 0.6) & (cen_z > 1.05) & (min_z > 0.85)


def build_full_meshes():
    data = np.load(ROOT / "mesh_data.npz")
    collection = bpy.data.collections.new("Home_Full_Mesh")
    meshes = []
    for i in range(4):
        pos = data[f"pos_{i}"]
        uv = data[f"uv_{i}"]
        idx = data[f"idx_{i}"].reshape(-1, 3)
        tex_name = str(data[f"texture_{i}"])
        coords = np.stack([pos[:, 0], pos[:, 1], pos[:, 2]], axis=1)

        mesh = bpy.data.meshes.new(f"Chunk{i}_mesh")
        mesh.from_pydata(coords.tolist(), [], idx.tolist())
        mesh.update()
        obj = bpy.data.objects.new(f"Chunk_{i}_{tex_name}", mesh)
        collection.objects.link(obj)

        uv_layer = mesh.uv_layers.new(name="UVMap")
        loop_verts = np.empty(len(mesh.loops), dtype=np.int32)
        mesh.loops.foreach_get("vertex_index", loop_verts)
        uvs = uv[loop_verts].copy()
        mode = os.environ.get("UV_MODE", "none")
        if "u" in mode:
            uvs[:, 0] = 1.0 - uvs[:, 0]
        if "v" in mode:
            uvs[:, 1] = 1.0 - uvs[:, 1]
        uv_layer.data.foreach_set("uv", uvs.ravel())

        mat = make_material(f"Atlas_{i}_{tex_name}", ROOT / "textures" / tex_name)
        mesh.materials.append(mat)
        for poly in mesh.polygons:
            poly.use_smooth = False
        meshes.append(obj)
    return collection, meshes


def build_filtered_collection(data, full_meshes, collection_name, prefix, keep_fn):
    collection = bpy.data.collections.new(collection_name)
    for i in range(4):
        mask = keep_fn(data, i)
        make_filtered_mesh(
            data, i, mask, f"{prefix}_Chunk_{i}", full_meshes[i], collection
        )
    return collection


def make_ortho_camera(name, loc, ortho, res, target=None):
    cam_data = bpy.data.cameras.new(f"{name}_Camera")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho
    cam_data.clip_start = 0.1
    cam_data.clip_end = 100.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = loc
    if target is not None:
        direction = Vector(target) - cam_obj.location
        cam_obj.rotation_mode = "QUATERNION"
        cam_obj.rotation_quaternion = direction.to_track_quat("-Z", "Y")
    return cam_obj, {"res": res, "ortho": ortho}


def build_overview_cameras():
    collection = bpy.data.collections.new("Cutaway_Overview_Cameras")
    specs = {
        "IsoOverview": dict(loc=(8.5, 9.5, 8.0), target=(0.0, 0.0, -0.5), ortho=14.5, res=(1800, 1350)),
        "IsoOverview2": dict(loc=(-8.5, 9.5, 8.0), target=(0.0, 0.0, -0.5), ortho=14.5, res=(1800, 1350)),
        "IsoOverview3": dict(loc=(8.0, -10.0, 8.0), target=(0.0, 0.0, -0.5), ortho=14.5, res=(1800, 1350)),
        "TopDown": dict(loc=(0.0, 0.0, 12.0), target=None, ortho=13.8, res=(1800, 1500)),
    }
    cams = {}
    for name, spec in specs.items():
        cam_obj, info = make_ortho_camera(
            name, spec["loc"], spec["ortho"], spec["res"], spec.get("target")
        )
        collection.objects.link(cam_obj)
        cams[name] = cam_obj
    return collection, cams


def build_pano_cameras():
    w1 = json.loads(json.load(open(ROOT / "work1.json"))["data"])
    collection = bpy.data.collections.new("Pano_Cameras_18")
    cameras = []
    for i, obs in enumerate(w1["observers"]):
        qd = obs["quaternion"]
        q = Quaternion((qd["w"], qd["x"], qd["y"], qd["z"]))
        rq = q.to_matrix()
        # canonical -> Blender basis mapping M: (x, y, z) -> (x, -z, y)
        M = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
        # Equirect pano centre is local +Z, image right is local -X, up is local +Y.
        # Blender cameras look along local -Z, with +X right and +Y up.
        r_blender = M @ rq @ Matrix.Diagonal((-1, 1, -1))
        loc = canonical_to_blender(obs["position"])

        cam_data = bpy.data.cameras.new(f"Pano{i + 1:02d}_Camera")
        cam_data.lens_unit = "FOV"
        cam_data.sensor_fit = "HORIZONTAL"
        cam_data.angle = math.radians(100.0)
        cam_data.clip_start = 0.05
        cam_data.clip_end = 100.0
        cam_obj = bpy.data.objects.new(f"Pano{i + 1:02d}", cam_data)
        cam_obj.location = loc
        cam_obj.rotation_mode = "QUATERNION"
        cam_obj.rotation_quaternion = r_blender.to_quaternion()
        collection.objects.link(cam_obj)
        cameras.append(cam_obj)
    return collection, cameras


def build_room_cameras():
    """Interior looking views per room, slightly elevated wide-angle."""
    w2 = json.loads(json.load(open(ROOT / "work2.json"))["data"])
    collection = bpy.data.collections.new("Room_Cameras")
    cameras = []
    for fi in w2["computed_data"]["floor_datas"]:
        for room in fi["rooms"]:
            pts = np.array([[p["x"], p["y"]] for p in room["path"]])
            wx = (pts[:, 0] - 37500.0) / 1000.0
            wy = (pts[:, 1] - 37500.0) / 1000.0
            cx, cy = float(wx.mean()), float(wy.mean())
            d = (wx - cx) ** 2 + (wy - cy) ** 2
            k = int(np.argmax(d))
            loc = Vector((float(wx[k]) * 0.85 + cx * 0.15, float(wy[k]) * 0.85 + cy * 0.15, 0.75))
            target = Vector((cx, cy, 0.1))
            direction = target - loc
            cam_data = bpy.data.cameras.new(f"Room_{room['name']}_Camera")
            cam_data.lens_unit = "FOV"
            cam_data.sensor_fit = "HORIZONTAL"
            cam_data.angle = math.radians(105.0)
            cam_data.clip_start = 0.05
            cam_obj = bpy.data.objects.new(f"Room_{room['name']}", cam_data)
            cam_obj.location = loc
            cam_obj.rotation_mode = "QUATERNION"
            cam_obj.rotation_quaternion = direction.to_track_quat("-Z", "Y")
            collection.objects.link(cam_obj)
            cameras.append(cam_obj)
    return collection, cameras


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    data = np.load(ROOT / "mesh_data.npz")
    world = make_world()

    full_collection, full_meshes = build_full_meshes()
    cutaway_collection = build_filtered_collection(
        data,
        full_meshes,
        "Home_Cutaway_NoCeiling",
        "Cutaway",
        lambda d, i: ~ceiling_mask(d, i),
    )
    ceiling_collection = build_filtered_collection(
        data,
        full_meshes,
        "Home_Ceiling_Only",
        "Ceiling",
        ceiling_mask,
    )

    overview_collection, overview_cams = build_overview_cameras()
    pano_collection, pano_cams = build_pano_cameras()
    room_collection, room_cams = build_room_cameras()

    ceiling_cam_collection = bpy.data.collections.new("Ceiling_Plan_Camera")
    ceiling_cam, ceiling_cam_info = make_ortho_camera(
        "CeilingTopDown", (0.0, 0.0, 12.0), 13.8, (1800, 1500)
    )
    ceiling_cam_collection.objects.link(ceiling_cam)

    # Scene 1: cutaway overview
    scene_a = bpy.context.scene
    scene_a.name = "01_Cutaway_Overview"
    scene_a.collection.children.link(cutaway_collection)
    scene_a.collection.children.link(overview_collection)
    configure_scene(scene_a, world, overview_cams["IsoOverview"], 1800, 1350)

    # Scene 2: complete interior with 18 panorama viewpoints
    scene_b = bpy.data.scenes.new("02_Interior_Full_360")
    scene_b.collection.children.link(full_collection)
    scene_b.collection.children.link(pano_collection)
    scene_b.collection.children.link(room_collection)
    configure_scene(scene_b, world, pano_cams[2], 1600, 900)  # Pano03 overview

    # Scene 3: ceiling-only plan for pipe routing
    scene_c = bpy.data.scenes.new("03_Ceiling_Pipes_Plan")
    scene_c.collection.children.link(ceiling_collection)
    scene_c.collection.children.link(ceiling_cam_collection)
    configure_scene(scene_c, world, ceiling_cam, 1800, 1500)

    # Pack all texture images so the .blend is self-contained and portable.
    for img in bpy.data.images:
        if img.source == "FILE" and img.packed_file is None:
            img.pack()

    readme = bpy.data.texts.new("README")
    readme.write(
        "Apartment photogrammetry reconstruction\n"
        "=======================================\n"
        "Scenes:\n"
        "  01_Cutaway_Overview   - ceiling removed; IsoOverview / IsoOverview2 / IsoOverview3 / TopDown cameras.\n"
        "  02_Interior_Full_360  - complete mesh with ceiling; Pano01..Pano18 cameras match the 18 VR viewpoints; Room_* cameras per room.\n"
        "  03_Ceiling_Pipes_Plan - ceiling triangles only; CeilingTopDown orthographic plan.\n"
        "Materials are emission-only (baked photogrammetry textures, no lighting needed).\n"
        "All four texture atlases are packed into this file.\n"
    )

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
    print("saved", BLEND_OUT)

    # Optional renders passed after -- as CameraName:OutputFile.png
    argv = sys.argv
    renders = argv[argv.index("--") + 1:] if "--" in argv else []
    if renders:
        outdir = ROOT / "renders"
        outdir.mkdir(exist_ok=True)
        overview_names = set(overview_cams.keys())
        for spec in renders:
            cam_name, out_name = spec.split(":")
            cam = bpy.data.objects.get(cam_name)
            if cam is None:
                print("Missing camera", cam_name)
                continue
            if cam_name in overview_names:
                sc, res = scene_a, (1800, 1500 if cam_name == "TopDown" else 1350)
            elif cam_name == "CeilingTopDown":
                sc, res = scene_c, (1800, 1500)
            else:
                sc, res = scene_b, (1280, 720)
            sc.camera = cam
            sc.render.resolution_x, sc.render.resolution_y = res
            sc.render.filepath = str(outdir / out_name)
            bpy.ops.render.render(write_still=True, scene=sc.name)
            print("rendered", out_name)


if __name__ == "__main__":
    main()

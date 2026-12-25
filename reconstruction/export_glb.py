#!/usr/bin/env python3
"""Export one scene from home_reconstruction.blend to a self-contained GLB.

Usage:
  Blender -b home_reconstruction.blend -S 01_Cutaway_Overview \
      --python export_glb.py -- /path/to/home_cutaway.glb
"""
import pathlib
import sys

import bpy

argv = sys.argv
out_path = pathlib.Path(argv[argv.index("--") + 1]).resolve()
out_path.parent.mkdir(parents=True, exist_ok=True)

scene = bpy.context.scene
meshes = [o for o in scene.objects if o.type == "MESH"]
if not meshes:
    raise SystemExit("No meshes in scene " + scene.name)

# Convert emission-only photogrammetry materials into textured PBR base-color
# materials so any glTF viewer (and our Three.js app) can read the atlas.
for obj in meshes:
    for mat in obj.data.materials:
        if mat is None or not mat.use_nodes:
            continue
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        tex = next((n for n in nodes if n.type == "TEX_IMAGE" and n.image), None)
        bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
        if tex is None or bsdf is None:
            continue
        if not bsdf.inputs["Base Color"].is_linked:
            links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = 0.0
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = 1.0
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = 0.0

bpy.ops.object.select_all(action="DESELECT")
for obj in meshes:
    obj.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]

bpy.ops.export_scene.gltf(
    filepath=str(out_path),
    export_format="GLB",
    use_selection=True,
    export_apply=True,
    export_yup=True,
    export_texcoords=True,
    export_normals=True,
    export_materials="EXPORT",
    export_image_format="JPEG",
    export_cameras=False,
    export_lights=False,
    export_animations=False,
)
print("EXPORTED", scene.name, len(meshes), "meshes ->", out_path)

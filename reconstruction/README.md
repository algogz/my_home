# PK01347055 Apartment Reconstruction

Real photogrammetry reconstruction of the apartment, built from the VR tour's
`.at3d` mesh and four 2048x2048 texture atlases.

## Main deliverables

- `home_reconstruction.blend` - self-contained Blender 5.2 file (all textures packed)
- `renders/floorplan_annotated.png` - corrected, annotated orthographic floor plan
- `renders/pipes_highlight_annotated.png` - red/blue conduit routing highlight map
- `renders/ceiling_plan_annotated.png` - ceiling-only pipe/routing plan
- `renders/cutaway_iso.png`, `cutaway_iso2.png` - 3D cutaway overview renders
- `renders/cutaway_top.png`, `ceiling_plan.png` - clean orthographic renders
- `renders/interior_preview_pano03.png`, `interior_pipe_detail_pano04.png` - interior previews

The 18 downloaded equirectangular panoramas and offline viewer live one level up
in `../vr_360_PK01347055/`.

## Scenes in `home_reconstruction.blend`

1. `01_Cutaway_Overview`
   - Ceiling triangles removed, walls and floor retained with original photographic textures.
   - Cameras: `IsoOverview` (default), `IsoOverview2`, `IsoOverview3`, `TopDown`.
2. `02_Interior_Full_360`
   - Complete mesh including ceilings.
   - Cameras `Pano01` ... `Pano18` reproduce the 18 VR panorama viewpoints.
   - Cameras `Room_其他A` ... `Room_其他I`, `Room_阳台` give per-room wide shots.
   - Default camera: `Pano03` (entrance overview with visible floor/ceiling conduits).
3. `03_Ceiling_Pipes_Plan`
   - Only ceiling triangles, viewed from above with orthographic camera `CeilingTopDown`.

Materials are emission-only, using the baked photogrammetry textures, so no
lighting setup is required. To render a scene, switch to that scene and choose a
camera in the Scene properties. The `README` text datablock inside the `.blend`
contains a short version of these notes.

## Floor plan correction

The earlier floor plan was generated from room polygons with an inverted Y axis
and missing Chinese glyphs. `renders/floorplan_annotated.png` fixes this:

- base image is the real reconstructed mesh with ceilings removed, viewed
  orthographically from above (same orientation as the VR minimap);
- room outlines use the corrected plan transform
  `X = (plan_x - 37500) / 1000`, `Y = (plan_y - 37500) / 1000` (no flip);
- Chinese labels and the 18 viewpoint numbers are baked with a system CJK font.

## Pipe and detail preservation

The model uses the actual photogrammetry textures, so floor screed conduit runs,
wall risers, junction boxes, ceiling wiring and construction details are preserved
as photographed. `pipes_highlight_annotated.png` is a visual color-extraction aid
(red/blue texture pixels brightened over a dimmed base), not a surveyed MEP drawing.

## Rebuild

```bash
/Applications/Blender.app/Contents/MacOS/Blender --background --python build_scene.py -- \
  TopDown:cutaway_top.png IsoOverview:cutaway_iso.png CeilingTopDown:ceiling_plan.png
python3 annotate_floorplan.py
python3 highlight_pipes.py
```

Decode/import helpers: `parse_at3d.py` (LZMA `.at3d` to `mesh_data.npz`) and
`build_scene.py` (mesh, materials, cameras, scenes, optional renders).

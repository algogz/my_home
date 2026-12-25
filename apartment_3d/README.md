# Home Survey — PK 01347055

Interactive 3D viewer for the recovered apartment scan. It uses the photogrammetry mesh and real 360° captures exported from the VR tour, and runs completely offline in a modern browser with WebGL 2.

## Run

```bash
./serve.sh            # http://localhost:8000
./serve.sh 8765       # custom port
HOST=0.0.0.0 ./serve.sh 8000   # expose to the local network (e.g. tablet)
```

Or manually:

```bash
python3 -m http.server 8000
```

Then open `http://localhost:8000/`. Opening `index.html` directly as a `file://` URL will not work because ES modules and GLB/JSON fetches require HTTP.

## Controls

| Mode | How to use |
| --- | --- |
| **01 Walk** | Click the view (or the start prompt) to lock the mouse, then move with `W A S D` / arrow keys and hold `Shift` to run. Drag to look around if pointer lock is unavailable. Walls and the apartment perimeter are collidable. |
| **02 Dollhouse** | Drag to orbit, right-drag (or two-finger drag) to pan, scroll to zoom. The ceiling-removed mesh exposes the floor, walls and conduit routes. |
| **03 Plan** | Orthographic top-down view of the ceiling-removed mesh. Drag to pan, scroll to zoom. Same orientation as the minimap. |

Other controls:

- Viewpoint rail: click any of the 18 capture points to teleport there; `[` / `]` cycle through captures; `1`–`9` jump to the first nine.
- Minimap: click anywhere inside a room polygon to teleport (in Walk mode). The cyan marker and wedge show position and facing.
- **360° Panorama** button (or `P`): opens the full-resolution equirectangular capture for the current viewpoint. Drag to pan, scroll to zoom, `←` / `→` switch captures, `Esc` closes.
- All 18 panoramas are available in Walk mode through the rail and in the panorama viewer.

## Layout

```
index.html          UI shell, controls, panorama dialog, loading screen
styles.css          Survey-instrument visual system and responsive layout
app.js              Three.js scene, first-person walk, orbit/plan cameras,
                    360° viewer, collision, minimap and viewpoint logic
serve.sh            Local HTTP launcher
build_assets.py     Rebuilds house_meta.json and floorplan.png from reconstruction/
build_minimap.py    Rebuilds assets/minimap.png from the ceiling-removed top render
assets/
  home_full.glb     Complete photogrammetry mesh (walls, floor, ceiling)
  home_cutaway.glb  Ceiling-removed mesh used by Dollhouse and Plan
  home_ceiling.glb  Optional ceiling-only mesh kept for other tools
  house_meta.json   Room polygons, viewpoint positions/forward vectors, metadata
  panos/            Full-resolution 360° equirectangular captures (18 JPEGs)
  thumbs/           Rail thumbnails
  minimap.png       Dark annotated plan used by the in-app minimap
  floorplan.png     Larger annotated floorplan from the reconstruction pipeline
vendor/             Three.js r170 module and OrbitControls/GLTFLoader addons
```

## Notes

- The scan is displayed with baked lighting in the textures (`MeshBasicMaterial`), so the model looks like the VR source without extra scene lights.
- The 18 panorama files are the original 360° images; they are not re-projected or cropped.
- `build_assets.py` and `build_minimap.py` require Python 3 with Pillow and the sibling `reconstruction/` directory (development-time only; not needed to run the viewer).
- The app is designed for desktop browsers; touch pan/orbit works, and a compact layout is provided for narrow screens. First-person keyboard movement is desktop-oriented.

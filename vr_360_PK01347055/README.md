# PK01347055 - 360 Panoramas

Each `pano_XX.jpg` is an equirectangular (2:1) 360-degree panorama, 4096x2048,
stitched from the six 2048x2048 cube-map faces of one VR point.

Open these files with any equirectangular/360 photo viewer, VR headset, or
panorama-capable gallery app.

`manifest.json` maps each file to its VR point index, floor-plan room name,
and position.

## Offline viewer

Double-click `index.html` to open the self-contained 360 gallery in a browser
(no web server or internet required). Click a point in the sidebar, drag to
look around, scroll to zoom, and use Left/Right arrow keys to switch points.

Rebuild it after changing panoramas or thumbnails with:

    python3 build_gallery.py

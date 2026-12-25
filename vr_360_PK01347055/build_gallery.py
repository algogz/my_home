#!/usr/bin/env python3
"""Build a self-contained offline 360 panorama gallery (index.html).

All panoramas, thumbnails, CSS and JS are embedded as data URIs so the page
can be opened directly from disk (file://) without a local web server.
"""

import base64
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def data_uri(path: Path, mime: str) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def main() -> None:
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    css = (HERE / "vendor" / "pannellum.css").read_text(encoding="utf-8")
    js = (HERE / "vendor" / "pannellum.js").read_text(encoding="utf-8").replace(
        "</script>", "<\\/script>"
    )

    scenes = {}
    buttons = []
    for p in manifest["panoramas"]:
        idx = p["index"] + 1
        sid = f"pano_{idx:02d}"
        room = p.get("room") or ""
        label = f"{idx:02d}" + (f" · {room}" if room else "")
        pano_uri = data_uri(HERE / p["file"], "image/jpeg")
        thumb_uri = data_uri(HERE / "thumbs" / p["file"], "image/jpeg")
        scenes[sid] = {
            "title": label,
            "type": "equirectangular",
            "panorama": pano_uri,
            "hfov": 100,
            "pitch": 0,
            "yaw": 0,
        }
        active = " active" if idx == 1 else ""
        buttons.append(
            f'<button class="scene-btn{active}" data-scene="{sid}" '
            f'data-label="{label}"><img class="thumb" src="{thumb_uri}" alt="">'
            f'<span class="label">{label}</span></button>'
        )

    html = """<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>360° Panorama Gallery · PK01347055</title>
<style>
__CSS__
  * { box-sizing: border-box; }
  html, body { margin: 0; height: 100%; overflow: hidden; background: #0b0c0f; color: #e8e8ea; font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", sans-serif; }
  #app { display: flex; height: 100vh; }
  aside { width: 252px; flex: none; background: #111318; border-right: 1px solid rgba(255,255,255,.08); display: flex; flex-direction: column; z-index: 2; }
  .brand { padding: 18px 16px 14px; border-bottom: 1px solid rgba(255,255,255,.07); }
  .brand .big { font-size: 20px; font-weight: 650; letter-spacing: -.01em; }
  .brand .sub { margin-top: 4px; font-size: 11px; color: #8b90a0; letter-spacing: .06em; text-transform: uppercase; }
  #scenes { flex: 1; overflow-y: auto; padding: 8px; display: flex; flex-direction: column; gap: 4px; }
  .scene-btn { display: flex; align-items: center; gap: 10px; width: 100%; padding: 6px; border-radius: 8px; background: transparent; border: 1px solid transparent; color: #d6d9e0; cursor: pointer; text-align: left; font: inherit; transition: background .15s, border-color .15s; }
  .scene-btn:hover { background: rgba(255,255,255,.06); }
  .scene-btn.active { background: rgba(96,165,250,.13); border-color: rgba(96,165,250,.45); color: #fff; }
  .thumb { width: 76px; height: 42px; flex: none; border-radius: 4px; object-fit: cover; background: #1b1e26; }
  .label { font-size: 12.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  main { flex: 1; min-width: 0; position: relative; }
  #panorama { width: 100%; height: 100%; }
  #hud { position: absolute; left: 16px; bottom: 16px; z-index: 3; pointer-events: none; padding: 7px 12px; border-radius: 999px; background: rgba(12,14,18,.66); backdrop-filter: blur(10px); border: 1px solid rgba(255,255,255,.1); font-size: 12px; color: #dfe3ec; }
  .pnlm-title-box { display: none !important; }
  #hint { position: absolute; right: 16px; top: 14px; z-index: 3; pointer-events: none; font-size: 11.5px; color: rgba(232,232,234,.58); background: rgba(12,14,18,.5); backdrop-filter: blur(8px); padding: 6px 10px; border-radius: 8px; }
  @media (max-width: 720px) {
    #app { flex-direction: column-reverse; }
    aside { width: 100%; height: 142px; border-right: none; border-top: 1px solid rgba(255,255,255,.08); }
    .brand { display: none; }
    #scenes { flex-direction: row; overflow-x: auto; overflow-y: hidden; padding: 10px; }
    .scene-btn { flex-direction: column; width: auto; min-width: 96px; gap: 5px; padding: 4px; }
    .thumb { width: 88px; height: 50px; }
    #hint { display: none; }
  }
</style>
</head>
<body>
<div id="app">
  <aside>
    <div class="brand">
      <div class="big">360° Gallery</div>
      <div class="sub">PK01347055 · __COUNT__ points</div>
    </div>
    <div id="scenes">__BUTTONS__</div>
  </aside>
  <main>
    <div id="panorama"></div>
    <div id="hud">__FIRST_LABEL__</div>
    <div id="hint">Drag to look · Scroll to zoom · ←/→ switch</div>
  </main>
</div>
<script>__JS__</script>
<script>
  var scenes = __SCENES__;
  var viewer = pannellum.viewer('panorama', {
    default: {
      firstScene: 'pano_01',
      sceneFadeDuration: 500,
      autoLoad: true,
      showControls: true,
      hfov: 100,
      minHfov: 35,
      maxHfov: 120
    },
    scenes: scenes
  });
  var order = Object.keys(scenes);
  var current = order[0];
  var hud = document.getElementById('hud');
  function setActive(id) {
    current = id;
    var buttons = document.querySelectorAll('.scene-btn');
    for (var i = 0; i < buttons.length; i++) {
      var btn = buttons[i];
      var active = btn.getAttribute('data-scene') === id;
      btn.classList.toggle('active', active);
      if (active) {
        hud.textContent = btn.getAttribute('data-label');
        btn.scrollIntoView({ block: 'nearest', inline: 'nearest' });
      }
    }
  }
  var allButtons = document.querySelectorAll('.scene-btn');
  for (var i = 0; i < allButtons.length; i++) {
    allButtons[i].addEventListener('click', function () {
      var id = this.getAttribute('data-scene');
      if (id !== current) {
        viewer.loadScene(id);
        setActive(id);
      }
    });
  }
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    var pos = order.indexOf(current);
    var next = (pos + (e.key === 'ArrowRight' ? 1 : -1) + order.length) % order.length;
    viewer.loadScene(order[next]);
    setActive(order[next]);
  });
  viewer.on('scenechange', function (id) { setActive(id); });
  setActive(order[0]);
</script>
</body>
</html>
"""
    first_label = buttons and scenes["pano_01"]["title"] or ""
    html = (
        html.replace("__CSS__", css)
        .replace("__JS__", js)
        .replace("__SCENES__", json.dumps(scenes, ensure_ascii=False))
        .replace("__BUTTONS__", "".join(buttons))
        .replace("__COUNT__", str(len(buttons)))
        .replace("__FIRST_LABEL__", first_label)
    )

    out = HERE / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    main()

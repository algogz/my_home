import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const ORTHO = { width: 13.8, height: 11.5 };
const EYE_OFFSET = 1.5;
const WALK_SPEED = 2.0;
const SPRINT_SPEED = 3.6;
const PLAYER_RADIUS = 0.26;
const PITCH_LIMIT = 1.2;

const KEY_MAP = {
  KeyW: 'w', KeyS: 's', KeyA: 'a', KeyD: 'd',
  ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right',
  ShiftLeft: 'shift', ShiftRight: 'shift'
};

const HINTS = {
  walk: 'Click view to capture mouse · W A S D walk · Shift run · Drag or mouse look · [ ] switch point · 1–9 jump',
  orbit: 'Drag to orbit · Right-drag to pan · Scroll to zoom · P for panorama',
  plan: 'Top-down plan · Ceiling removed · Drag to pan · Scroll to zoom · Same orientation as floorplate'
};

const dom = {
  canvas: document.getElementById('scene'),
  loading: document.getElementById('loading'),
  loadFill: document.getElementById('load-fill'),
  loadPct: document.getElementById('load-pct'),
  loadStatus: document.getElementById('load-status'),
  loadingNote: document.getElementById('loading-note'),
  vpList: document.getElementById('viewpoint-list'),
  vpCount: document.getElementById('vp-count'),
  teleZone: document.getElementById('tele-zone'),
  teleEye: document.getElementById('tele-eye'),
  telePos: document.getElementById('tele-pos'),
  minimapPanel: document.getElementById('minimap-panel'),
  minimapFrame: document.getElementById('minimap-frame'),
  mapPin: document.getElementById('map-pin'),
  pinWedge: document.getElementById('pin-wedge'),
  mapMode: document.getElementById('map-mode'),
  startPrompt: document.getElementById('start-prompt'),
  hintMode: document.getElementById('hint-mode'),
  hintText: document.getElementById('hint-text'),
  modeButtons: Array.from(document.querySelectorAll('.mode-btn')),
  openPano: document.getElementById('open-pano'),
  panoModal: document.getElementById('pano-modal'),
  panoCanvas: document.getElementById('pano-canvas'),
  panoClose: document.getElementById('pano-close'),
  panoPrev: document.getElementById('pano-prev'),
  panoNext: document.getElementById('pano-next'),
  panoLoading: document.getElementById('pano-loading'),
  panoCount: document.getElementById('pano-count'),
  panoRoom: document.getElementById('pano-room')
};

let renderer, scene, walkCam, orbitCam, topCam, orbitControls, topControls, grid;
let meta = null, rooms = [], viewpoints = [];
let models = {};
let collisionMeshes = [];
let ready = false;
let mode = 'walk';
let activeCamera = null;
let currentVpId = null;
let promptDismissed = false;
let orbitInitialized = false;
let vpButtons = new Map();
let lastTelemetryTime = 0;
let lastTime = performance.now();

const keys = new Set();
const walk = {
  x: -4.2988, z: -0.3145, y: 0.2, floorY: -1.28, targetY: 0.2,
  yaw: 0, pitch: 0
};

let pointerDown = false;
let dragPointerId = null;
let lastPX = 0, lastPY = 0, pointerTravel = 0;

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const pad2 = (n) => String(n).padStart(2, '0');

/* ---------- Graphics setup ---------- */
function initGraphics() {
  renderer = new THREE.WebGLRenderer({
    canvas: dom.canvas,
    antialias: true,
    powerPreference: 'high-performance'
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NoToneMapping;

  scene = new THREE.Scene();
  scene.background = new THREE.Color(0x070b0d);

  walkCam = new THREE.PerspectiveCamera(72, window.innerWidth / window.innerHeight, 0.05, 90);
  walkCam.rotation.order = 'YXZ';
  orbitCam = new THREE.PerspectiveCamera(32, window.innerWidth / window.innerHeight, 0.1, 140);
  orbitCam.position.set(12.4, 11.1, -13.5);

  topCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 60);
  topCam.position.set(0, 14, 0);
  topCam.up.set(0, 0, -1);
  topCam.lookAt(0, 0, 0);
  activeCamera = walkCam;

  orbitControls = new OrbitControls(orbitCam, dom.canvas);
  orbitControls.enabled = false;
  orbitControls.enableDamping = true;
  orbitControls.dampingFactor = 0.075;
  orbitControls.minDistance = 5;
  orbitControls.maxDistance = 42;
  orbitControls.maxPolarAngle = Math.PI * 0.495;
  orbitControls.target.set(0, -0.25, 0.08);
  orbitControls.update();

  topControls = new OrbitControls(topCam, dom.canvas);
  topControls.enabled = false;
  topControls.enableRotate = false;
  topControls.enableDamping = false;
  topControls.screenSpacePanning = true;
  topControls.mouseButtons = { LEFT: THREE.MOUSE.PAN, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.PAN };
  topControls.touches = { ONE: THREE.TOUCH.PAN, TWO: THREE.TOUCH.DOLLY_PAN };
  topControls.minZoom = 0.55;
  topControls.maxZoom = 3.4;
  topControls.target.set(0, 0, 0);
  topControls.update();

  grid = new THREE.GridHelper(22, 22, 0x3b5660, 0x1a282d);
  grid.material.transparent = true;
  grid.material.opacity = 0.42;
  grid.material.depthWrite = false;
  grid.position.y = -1.72;
  grid.visible = false;
  scene.add(grid);

  updateTopFrustum();
}

function updateTopFrustum() {
  if (!topCam) return;
  const aspect = window.innerWidth / window.innerHeight;
  const halfH = Math.max(7.2, 9.2 / aspect);
  const halfW = halfH * aspect;
  topCam.left = -halfW;
  topCam.right = halfW;
  topCam.top = halfH;
  topCam.bottom = -halfH;
  topCam.updateProjectionMatrix();
}

function onResize() {
  if (!renderer) return;
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(w, h);
  walkCam.aspect = w / h;
  walkCam.updateProjectionMatrix();
  orbitCam.aspect = w / h;
  orbitCam.updateProjectionMatrix();
  updateTopFrustum();
  if (panoState.open) resizePano();
}
window.addEventListener('resize', onResize);

/* ---------- Geometry helpers ---------- */
const floorRaycaster = new THREE.Raycaster();
const wallRaycaster = new THREE.Raycaster();
const DOWN = new THREE.Vector3(0, -1, 0);
const FLOOR_ORIGIN = new THREE.Vector3();
const WALL_DIRS = Array.from({ length: 6 }, (_, i) => {
  const angle = (i * Math.PI) / 3;
  return new THREE.Vector3(Math.cos(angle), 0, Math.sin(angle));
});
const torsoOrigin = new THREE.Vector3();

function floorAt(x, z) {
  if (!collisionMeshes.length) return null;
  FLOOR_ORIGIN.set(x, 1.8, z);
  floorRaycaster.set(FLOOR_ORIGIN, DOWN);
  floorRaycaster.near = 0;
  floorRaycaster.far = 5.8;
  const hits = floorRaycaster.intersectObjects(collisionMeshes, false);
  let floor = null;
  for (const hit of hits) {
    const y = hit.point.y;
    if (y > -1.95 && y < 0.35 && (floor === null || y < floor)) floor = y;
  }
  return floor;
}

function canStandAt(x, z) {
  const floor = floorAt(x, z);
  if (floor === null) return false;
  torsoOrigin.set(x, floor + EYE_OFFSET - 0.77, z);
  for (const dir of WALL_DIRS) {
    wallRaycaster.set(torsoOrigin, dir);
    wallRaycaster.near = 0;
    wallRaycaster.far = PLAYER_RADIUS;
    if (wallRaycaster.intersectObjects(collisionMeshes, false).length > 0) return false;
  }
  return true;
}

function pointInPolygon(x, z, points) {
  let inside = false;
  for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
    const xi = points[i][0], zi = points[i][1];
    const xj = points[j][0], zj = points[j][1];
    const intersect = ((zi > z) !== (zj > z)) && (x < ((xj - xi) * (z - zi)) / (zj - zi) + xi);
    if (intersect) inside = !inside;
  }
  return inside;
}

function roomAt(x, z) {
  for (const room of rooms) {
    if (pointInPolygon(x, z, room.points)) return room;
  }
  return null;
}

/* ---------- Loading ---------- */
function setLoadProgress(fraction, status) {
  const pct = clamp(Math.round(fraction * 100), 0, 100);
  dom.loadFill.style.width = `${pct}%`;
  dom.loadPct.textContent = `${pct}%`;
  if (status) dom.loadStatus.textContent = status;
}

function prepareModel(root) {
  const maxAniso = renderer.capabilities.getMaxAnisotropy();
  root.traverse((obj) => {
    if (!obj.isMesh) return;
    const src = Array.isArray(obj.material) ? obj.material[0] : obj.material;
    const map = src.map || src.emissiveMap || null;
    if (map) {
      map.colorSpace = THREE.SRGBColorSpace;
      map.anisotropy = Math.min(8, maxAniso);
      map.needsUpdate = true;
    }
    const basic = new THREE.MeshBasicMaterial({
      map,
      color: 0xffffff,
      side: THREE.DoubleSide,
      toneMapped: false
    });
    obj.material = basic;
    src.dispose();
    obj.frustumCulled = true;
  });
  return root;
}

async function loadModels() {
  const list = [
    { key: 'full', url: './assets/home_full.glb' },
    { key: 'cutaway', url: './assets/home_cutaway.glb' }
  ];
  const loader = new GLTFLoader();
  const fractions = list.map(() => 0);
  const refresh = () => {
    const sum = fractions.reduce((a, b) => a + b, 0);
    setLoadProgress(sum / list.length, 'Loading photogrammetry mesh');
  };

  const results = await Promise.all(list.map((item, idx) => new Promise((resolve, reject) => {
    loader.load(
      item.url,
      (gltf) => {
        fractions[idx] = 1;
        refresh();
        resolve({ key: item.key, root: gltf.scene });
      },
      (event) => {
        if (event && event.lengthComputable && event.total > 0) {
          fractions[idx] = clamp(event.loaded / event.total, 0, 0.98);
        } else if (event && event.loaded) {
          fractions[idx] = 0.45;
        }
        refresh();
      },
      (error) => reject(new Error(`Failed to load ${item.url}: ${error && error.message ? error.message : error}`))
    );
  })));

  setLoadProgress(1, 'Preparing textures');
  for (const { key, root } of results) {
    models[key] = prepareModel(root);
    models[key].visible = false;
    scene.add(models[key]);
  }
  models.full.traverse((obj) => {
    if (obj.isMesh) collisionMeshes.push(obj);
  });
  scene.updateMatrixWorld(true);
}

function showLoadError(error) {
  console.error(error);
  dom.loadStatus.textContent = 'Load failed';
  dom.loadPct.textContent = '—';
  dom.loadingNote.hidden = false;
  const detail = error && error.message ? error.message : String(error);
  dom.loadingNote.textContent =
    'Could not load the 3D scene assets.\n' +
    'Serve this folder over HTTP with:\n' +
    'python3 -m http.server 8000\n' +
    'then open http://localhost:8000\n\n' +
    detail;
}

/* ---------- UI construction ---------- */
function buildViewpointUI() {
  dom.vpList.innerHTML = '';
  vpButtons = new Map();
  dom.vpCount.textContent = `${viewpoints.length} / CAPTURES`;
  for (const vp of viewpoints) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'vp-item';
    btn.dataset.id = String(vp.id);
    const index = document.createElement('span');
    index.className = 'vp-index';
    index.textContent = pad2(vp.id);
    const img = document.createElement('img');
    img.src = `./assets/${vp.thumb}`;
    img.alt = '';
    img.loading = 'lazy';
    img.draggable = false;
    const metaEl = document.createElement('span');
    metaEl.className = 'vp-meta';
    const name = document.createElement('span');
    name.className = 'vp-name';
    name.textContent = `Pano ${pad2(vp.id)}`;
    const room = document.createElement('span');
    room.className = 'vp-room';
    room.textContent = vp.label;
    metaEl.append(name, room);
    btn.append(index, img, metaEl);
    btn.addEventListener('click', () => {
      if (!ready) return;
      if (mode !== 'walk') setMode('walk');
      teleportToViewpoint(vp.id, { scroll: false });
      dismissPrompt();
      btn.blur();
    });
    dom.vpList.appendChild(btn);
    vpButtons.set(vp.id, btn);
  }
}

function setActiveViewpoint(id, scrollIntoView = false) {
  currentVpId = id;
  for (const [btnId, btn] of vpButtons) {
    const active = btnId === id;
    btn.classList.toggle('is-active', active);
    if (active && scrollIntoView) btn.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }
}

function clearActiveViewpoint() {
  currentVpId = null;
  for (const btn of vpButtons.values()) btn.classList.remove('is-active');
}

function dismissPrompt() {
  if (promptDismissed) return;
  promptDismissed = true;
  dom.startPrompt.classList.add('is-hidden');
}

/* ---------- Mode & camera ---------- */
function updateHint() {
  const locked = document.pointerLockElement === dom.canvas;
  if (mode === 'walk') {
    dom.hintMode.textContent = locked ? 'WALK · LOCKED' : 'WALK';
  } else if (mode === 'orbit') {
    dom.hintMode.textContent = 'DOLLHOUSE';
  } else {
    dom.hintMode.textContent = 'PLAN';
  }
  dom.hintText.textContent = HINTS[mode];
  dom.mapMode.textContent = mode === 'walk' ? 'WALK' : mode === 'orbit' ? 'ORBIT' : 'PLAN';
}

function applyWalkCamera() {
  walkCam.position.set(walk.x, walk.y, walk.z);
  walkCam.rotation.set(walk.pitch, walk.yaw, 0, 'YXZ');
}

function setMode(nextMode) {
  if (!ready || nextMode === mode) return;
  if (document.pointerLockElement === dom.canvas) document.exitPointerLock();
  keys.clear();
  pointerDown = false;
  dragPointerId = null;
  mode = nextMode;

  for (const btn of dom.modeButtons) {
    btn.classList.toggle('is-active', btn.dataset.mode === mode);
  }

  models.full.visible = mode === 'walk';
  models.cutaway.visible = mode === 'orbit' || mode === 'plan';
  grid.visible = mode === 'orbit';
  orbitControls.enabled = mode === 'orbit';
  topControls.enabled = mode === 'plan';

  if (mode === 'walk') {
    activeCamera = walkCam;
    applyWalkCamera();
  } else if (mode === 'orbit') {
    activeCamera = orbitCam;
    if (!orbitInitialized) {
      orbitCam.position.set(12.4, 11.1, -13.5);
      orbitControls.target.set(0, -0.25, 0.08);
      orbitInitialized = true;
    }
    orbitControls.update();
  } else {
    activeCamera = topCam;
    topControls.update();
  }

  dom.minimapPanel.classList.toggle('is-static', mode !== 'walk');
  dom.startPrompt.classList.toggle('is-hidden', mode !== 'walk' || promptDismissed);
  updateHint();
  updateTelemetry();
  updateMinimap();
}

function teleportToViewpoint(id, options = {}) {
  const vp = viewpoints.find((item) => item.id === id);
  if (!vp) return;
  const floor = floorAt(vp.position[0], vp.position[2]);
  walk.x = vp.position[0];
  walk.z = vp.position[2];
  walk.floorY = floor !== null ? floor : vp.position[1] - EYE_OFFSET;
  walk.y = walk.targetY = walk.floorY + EYE_OFFSET;
  const f = new THREE.Vector3(vp.forward[0], vp.forward[1], vp.forward[2]);
  if (f.lengthSq() < 1e-6) f.set(0, 0, -1);
  f.normalize();
  walk.yaw = Math.atan2(-f.x, -f.z);
  walk.pitch = clamp(Math.asin(clamp(f.y, -1, 1)), -PITCH_LIMIT, PITCH_LIMIT);
  applyWalkCamera();
  setActiveViewpoint(vp.id, Boolean(options.scroll));
  updateMinimap();
  updateTelemetry();
}

function nearestViewpointId() {
  let bestId = viewpoints[0] ? viewpoints[0].id : null;
  let bestDist = Infinity;
  for (const vp of viewpoints) {
    const dx = vp.position[0] - walk.x;
    const dz = vp.position[2] - walk.z;
    const d = dx * dx + dz * dz;
    if (d < bestDist) {
      bestDist = d;
      bestId = vp.id;
    }
  }
  return bestId;
}

function cycleViewpoint(direction) {
  if (!viewpoints.length) return;
  const current = currentVpId !== null ? currentVpId : nearestViewpointId();
  const idx = viewpoints.findIndex((vp) => vp.id === current);
  const next = viewpoints[(idx + direction + viewpoints.length) % viewpoints.length];
  teleportToViewpoint(next.id, { scroll: true });
  dismissPrompt();
}

/* ---------- Walk update ---------- */
function tryStep(dx, dz) {
  const nx = walk.x + dx;
  const nz = walk.z + dz;
  if (canStandAt(nx, nz)) {
    walk.x = nx;
    walk.z = nz;
    return true;
  }
  if (Math.abs(dx) > 1e-5 && canStandAt(walk.x + dx, walk.z)) {
    walk.x += dx;
    return true;
  }
  if (Math.abs(dz) > 1e-5 && canStandAt(walk.x, walk.z + dz)) {
    walk.z += dz;
    return true;
  }
  return false;
}

function updateWalk(dt) {
  const forward = (keys.has('w') || keys.has('up') ? 1 : 0) - (keys.has('s') || keys.has('down') ? 1 : 0);
  const strafe = (keys.has('d') || keys.has('right') ? 1 : 0) - (keys.has('a') || keys.has('left') ? 1 : 0);

  if (forward !== 0 || strafe !== 0) {
    const len = Math.hypot(forward, strafe);
    const f = forward / len;
    const s = strafe / len;
    const speed = keys.has('shift') ? SPRINT_SPEED : WALK_SPEED;
    const sin = Math.sin(walk.yaw);
    const cos = Math.cos(walk.yaw);
    const dx = (-sin * f + cos * s) * speed * dt;
    const dz = (-cos * f - sin * s) * speed * dt;
    const steps = Math.max(1, Math.ceil(Math.hypot(dx, dz) / 0.09));
    let moved = false;
    for (let i = 0; i < steps; i++) {
      if (tryStep(dx / steps, dz / steps)) moved = true;
      else break;
    }
    if (moved) {
      const floor = floorAt(walk.x, walk.z);
      if (floor !== null) walk.floorY = floor;
      if (currentVpId !== null) clearActiveViewpoint();
      updateMinimap();
      updateTelemetry();
      dismissPrompt();
    }
  }

  const targetY = walk.floorY + EYE_OFFSET;
  walk.y += (targetY - walk.y) * (1 - Math.exp(-10 * dt));
  applyWalkCamera();
}

/* ---------- Telemetry & minimap ---------- */
function updateTelemetry() {
  if (!ready) return;
  if (mode === 'walk') {
    const room = roomAt(walk.x, walk.z);
    dom.teleZone.textContent = room ? room.label : 'Passage';
    dom.teleEye.textContent = `${EYE_OFFSET.toFixed(2)} m`;
    dom.telePos.textContent = `${walk.x.toFixed(2)} / ${walk.z.toFixed(2)}`;
  } else if (mode === 'orbit') {
    dom.teleZone.textContent = 'Dollhouse';
    dom.teleEye.textContent = 'Free';
    dom.telePos.textContent = 'Orbit / pan';
  } else {
    dom.teleZone.textContent = 'Plan view';
    dom.teleEye.textContent = 'Ortho';
    dom.telePos.textContent = 'Top-down';
  }
}

function updateMinimap() {
  if (!meta) return;
  const u = walk.x / ORTHO.width + 0.5;
  const v = walk.z / ORTHO.height + 0.5;
  dom.mapPin.style.left = `${u * 100}%`;
  dom.mapPin.style.top = `${v * 100}%`;
  dom.pinWedge.style.transform = `rotate(${-walk.yaw}rad)`;
}

/* ---------- Input ---------- */
function requestPointerLock() {
  if (mode !== 'walk' || !ready) return;
  try {
    const result = dom.canvas.requestPointerLock ? dom.canvas.requestPointerLock() : null;
    if (result && typeof result.catch === 'function') result.catch(() => {});
  } catch (e) {
    // Pointer lock may be unavailable; drag-look remains usable.
  }
}

function bindEvents() {
  for (const btn of dom.modeButtons) {
    btn.addEventListener('click', () => {
      setMode(btn.dataset.mode);
      btn.blur();
    });
  }

  dom.openPano.addEventListener('click', () => {
    if (!ready) return;
    openPano();
    dom.openPano.blur();
  });
  dom.panoClose.addEventListener('click', closePano);
  dom.panoPrev.addEventListener('click', () => cyclePano(-1));
  dom.panoNext.addEventListener('click', () => cyclePano(1));
  dom.panoModal.addEventListener('pointerdown', (e) => {
    if (e.target === dom.panoModal) closePano();
  });

  dom.startPrompt.addEventListener('click', () => {
    dismissPrompt();
    requestPointerLock();
  });
  dom.startPrompt.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      dom.startPrompt.click();
    }
  });

  dom.canvas.addEventListener('pointerdown', (e) => {
    if (!ready || mode !== 'walk' || panoState.open) return;
    if (document.pointerLockElement === dom.canvas) return;
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    pointerDown = true;
    dragPointerId = e.pointerId;
    lastPX = e.clientX;
    lastPY = e.clientY;
    pointerTravel = 0;
    try { dom.canvas.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
  });

  dom.canvas.addEventListener('pointermove', (e) => {
    if (!pointerDown || e.pointerId !== dragPointerId || mode !== 'walk') return;
    if (document.pointerLockElement === dom.canvas) return;
    const dx = e.clientX - lastPX;
    const dy = e.clientY - lastPY;
    lastPX = e.clientX;
    lastPY = e.clientY;
    pointerTravel += Math.abs(dx) + Math.abs(dy);
    if (pointerTravel > 3) dismissPrompt();
    walk.yaw -= dx * 0.0032;
    walk.pitch = clamp(walk.pitch - dy * 0.0032, -PITCH_LIMIT, PITCH_LIMIT);
    applyWalkCamera();
    updateMinimap();
  });

  dom.canvas.addEventListener('pointerup', (e) => {
    if (!pointerDown || e.pointerId !== dragPointerId) return;
    pointerDown = false;
    dragPointerId = null;
    try { dom.canvas.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
    if (mode === 'walk' && pointerTravel < 6 && !panoState.open && document.pointerLockElement !== dom.canvas) {
      dismissPrompt();
      requestPointerLock();
    }
  });

  dom.canvas.addEventListener('pointercancel', (e) => {
    if (e.pointerId === dragPointerId) {
      pointerDown = false;
      dragPointerId = null;
    }
  });

  document.addEventListener('mousemove', (e) => {
    if (document.pointerLockElement !== dom.canvas || mode !== 'walk' || panoState.open) return;
    walk.yaw -= e.movementX * 0.0022;
    walk.pitch = clamp(walk.pitch - e.movementY * 0.0022, -PITCH_LIMIT, PITCH_LIMIT);
    applyWalkCamera();
    updateMinimap();
  });

  document.addEventListener('pointerlockchange', () => {
    const locked = document.pointerLockElement === dom.canvas;
    document.body.classList.toggle('pointer-locked', locked);
    if (locked) dismissPrompt();
    updateHint();
  });

  window.addEventListener('keydown', (e) => {
    if (panoState.open) {
      if (e.key === 'Escape') { e.preventDefault(); closePano(); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); cyclePano(-1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); cyclePano(1); }
      return;
    }
    if (!ready) return;
    const tag = document.activeElement && document.activeElement.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA') return;

    if (e.code === 'KeyP') {
      if (e.repeat) return;
      e.preventDefault();
      openPano();
      return;
    }
    if (e.key === 'Escape') return;

    if (mode === 'walk') {
      if (e.code === 'BracketLeft' || e.code === 'BracketRight') {
        if (e.repeat) return;
        e.preventDefault();
        cycleViewpoint(e.code === 'BracketRight' ? 1 : -1);
        return;
      }
      if (/^Digit[1-9]$/.test(e.code)) {
        if (e.repeat) return;
        e.preventDefault();
        const id = Number(e.code.slice(5));
        if (viewpoints.some((vp) => vp.id === id)) {
          teleportToViewpoint(id, { scroll: true });
          dismissPrompt();
        }
        return;
      }
    }

    const mapped = KEY_MAP[e.code];
    if (mapped) {
      keys.add(mapped);
      if (mode === 'walk') e.preventDefault();
      dismissPrompt();
    }
  });

  window.addEventListener('keyup', (e) => {
    const mapped = KEY_MAP[e.code];
    if (mapped) keys.delete(mapped);
  });

  window.addEventListener('blur', () => keys.clear());

  dom.minimapFrame.addEventListener('click', (e) => {
    if (!ready) return;
    const rect = dom.minimapFrame.getBoundingClientRect();
    const u = (e.clientX - rect.left) / rect.width;
    const v = (e.clientY - rect.top) / rect.height;
    if (u < 0 || u > 1 || v < 0 || v > 1) return;
    const x = (u - 0.5) * ORTHO.width;
    const z = (v - 0.5) * ORTHO.height;
    if (!roomAt(x, z)) return;
    if (!canStandAt(x, z)) return;
    const floor = floorAt(x, z);
    if (floor === null) return;
    if (mode !== 'walk') setMode('walk');
    walk.x = x;
    walk.z = z;
    walk.floorY = floor;
    walk.y = walk.targetY = floor + EYE_OFFSET;
    clearActiveViewpoint();
    applyWalkCamera();
    updateMinimap();
    updateTelemetry();
    dismissPrompt();
    dom.minimapFrame.classList.remove('is-pulse');
    void dom.minimapFrame.offsetWidth;
    dom.minimapFrame.classList.add('is-pulse');
  });
}

/* ---------- Panorama modal ---------- */
const panoState = {
  renderer: null,
  scene: null,
  camera: null,
  material: null,
  open: false,
  vpId: 3,
  yaw: 0,
  pitch: 0,
  fov: 75,
  drag: false,
  lastX: 0,
  lastY: 0,
  loadToken: 0
};

function ensurePano() {
  if (panoState.renderer) return;
  panoState.renderer = new THREE.WebGLRenderer({
    canvas: dom.panoCanvas,
    antialias: true,
    powerPreference: 'high-performance'
  });
  panoState.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  panoState.renderer.outputColorSpace = THREE.SRGBColorSpace;
  panoState.renderer.toneMapping = THREE.NoToneMapping;

  panoState.scene = new THREE.Scene();
  panoState.camera = new THREE.PerspectiveCamera(75, 1, 0.1, 200);
  panoState.camera.rotation.order = 'YXZ';

  panoState.material = new THREE.MeshBasicMaterial({
    color: 0x000000,
    side: THREE.BackSide,
    toneMapped: false
  });
  const sphere = new THREE.Mesh(new THREE.SphereGeometry(50, 64, 40), panoState.material);
  sphere.rotation.y = Math.PI / 2;
  panoState.scene.add(sphere);

  dom.panoCanvas.addEventListener('pointerdown', (e) => {
    if (!panoState.open) return;
    panoState.drag = true;
    panoState.lastX = e.clientX;
    panoState.lastY = e.clientY;
    try { dom.panoCanvas.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
  });
  dom.panoCanvas.addEventListener('pointermove', (e) => {
    if (!panoState.drag) return;
    const dx = e.clientX - panoState.lastX;
    const dy = e.clientY - panoState.lastY;
    panoState.lastX = e.clientX;
    panoState.lastY = e.clientY;
    panoState.yaw -= dx * 0.003;
    panoState.pitch = clamp(panoState.pitch - dy * 0.003, -1.4, 1.4);
  });
  const endPanoDrag = () => { panoState.drag = false; };
  dom.panoCanvas.addEventListener('pointerup', endPanoDrag);
  dom.panoCanvas.addEventListener('pointercancel', endPanoDrag);
  dom.panoCanvas.addEventListener('wheel', (e) => {
    if (!panoState.open) return;
    e.preventDefault();
    panoState.fov = clamp(panoState.fov + e.deltaY * 0.04, 35, 100);
    panoState.camera.fov = panoState.fov;
    panoState.camera.updateProjectionMatrix();
  }, { passive: false });
}

function resizePano() {
  if (!panoState.renderer) return;
  const parent = dom.panoCanvas.parentElement;
  const rect = parent.getBoundingClientRect();
  const w = Math.max(1, Math.floor(rect.width));
  const h = Math.max(1, Math.floor(rect.height));
  panoState.renderer.setSize(w, h, false);
  panoState.camera.aspect = w / h;
  panoState.camera.updateProjectionMatrix();
}

function updatePanoHeader() {
  const vp = viewpoints.find((item) => item.id === panoState.vpId);
  dom.panoCount.textContent = `${pad2(panoState.vpId)} / ${pad2(viewpoints.length)}`;
  dom.panoRoom.textContent = vp ? vp.label : '—';
}

function loadPanoTexture(id) {
  const vp = viewpoints.find((item) => item.id === id);
  if (!vp) return;
  const url = `${meta.panoBase}${vp.file}`;
  const token = ++panoState.loadToken;
  dom.panoLoading.hidden = false;
  dom.panoLoading.classList.remove('is-error');
  dom.panoLoading.textContent = 'Loading panorama…';

  new THREE.TextureLoader().load(
    url,
    (texture) => {
      if (token !== panoState.loadToken || !panoState.open) {
        texture.dispose();
        return;
      }
      texture.colorSpace = THREE.SRGBColorSpace;
      texture.anisotropy = Math.min(8, panoState.renderer.capabilities.getMaxAnisotropy());
      const previous = panoState.material.map;
      panoState.material.map = texture;
      panoState.material.color.set(0xffffff);
      panoState.material.needsUpdate = true;
      if (previous) previous.dispose();
      dom.panoLoading.hidden = true;
    },
    undefined,
    (err) => {
      if (token !== panoState.loadToken) return;
      dom.panoLoading.hidden = false;
      dom.panoLoading.classList.add('is-error');
      dom.panoLoading.textContent = 'Unable to load panorama. Serve this folder over HTTP: python3 -m http.server 8000';
      console.error('Failed to load panorama', url, err);
    }
  );
}

function openPano(requestedId) {
  if (!ready) return;
  if (document.pointerLockElement === dom.canvas) document.exitPointerLock();
  dismissPrompt();
  ensurePano();
  keys.clear();
  pointerDown = false;
  dragPointerId = null;
  panoState.open = true;
  panoState.vpId = requestedId || currentVpId || nearestViewpointId() || viewpoints[0].id;
  panoState.yaw = 0;
  panoState.pitch = 0;
  panoState.fov = 75;
  panoState.camera.fov = 75;
  panoState.camera.updateProjectionMatrix();
  dom.panoModal.hidden = false;
  updatePanoHeader();
  resizePano();
  loadPanoTexture(panoState.vpId);
  dom.panoClose.focus();
}

function closePano() {
  if (!panoState.open) return;
  panoState.open = false;
  panoState.drag = false;
  panoState.loadToken++;
  dom.panoModal.hidden = true;
  if (document.activeElement === dom.panoClose) dom.panoClose.blur();
  keys.clear();
}

function cyclePano(direction) {
  if (!panoState.open || !viewpoints.length) return;
  const idx = viewpoints.findIndex((vp) => vp.id === panoState.vpId);
  const next = viewpoints[(idx + direction + viewpoints.length) % viewpoints.length];
  panoState.vpId = next.id;
  updatePanoHeader();
  loadPanoTexture(panoState.vpId);
}

function renderPano() {
  panoState.camera.rotation.set(panoState.pitch, panoState.yaw, 0, 'YXZ');
  panoState.renderer.render(panoState.scene, panoState.camera);
}

/* ---------- Main loop ---------- */
function animate(now) {
  requestAnimationFrame(animate);
  const dt = Math.min(0.05, Math.max(0.001, (now - lastTime) / 1000));
  lastTime = now;
  if (!ready) return;

  if (panoState.open) {
    renderPano();
    return;
  }

  if (mode === 'walk') {
    updateWalk(dt);
  } else if (mode === 'orbit') {
    orbitControls.update();
  } else {
    topControls.update();
  }

  renderer.render(scene, activeCamera);

  if (now - lastTelemetryTime > 160) {
    updateTelemetry();
    lastTelemetryTime = now;
  }
}

/* ---------- Boot ---------- */
async function boot() {
  if (window.location.protocol === 'file:') {
    throw new Error('This app must be served over HTTP, not opened as a local file.');
  }
  initGraphics();
  bindEvents();

  const metaResponse = await fetch('./assets/house_meta.json');
  if (!metaResponse.ok) throw new Error(`Failed to load house_meta.json (HTTP ${metaResponse.status})`);
  meta = await metaResponse.json();
  rooms = meta.rooms;
  viewpoints = meta.viewpoints.slice().sort((a, b) => a.id - b.id);
  buildViewpointUI();

  await loadModels();

  ready = true;
  mode = 'walk';
  activeCamera = walkCam;
  models.full.visible = true;
  models.cutaway.visible = false;
  grid.visible = false;
  orbitControls.enabled = false;
  topControls.enabled = false;

  const startVp = viewpoints.find((vp) => vp.id === 3) || viewpoints[0];
  teleportToViewpoint(startVp.id, { scroll: true });
  updateHint();
  updateTelemetry();
  updateMinimap();
  updateTopFrustum();

  setLoadProgress(1, 'Ready');
  dom.loading.classList.add('is-done');
  window.setTimeout(() => { dom.loading.hidden = true; }, 650);

  requestAnimationFrame(animate);
}

boot().catch(showLoadError);

/**
 * 뇌 보기 무대 — renderer · 카메라 · 돌리기(OrbitControls) · 그리기 고리 · 누른 점 찾기 · 정리.
 *
 * - WebGL 은 failIfMajorPerformanceCaveat 로 연다. 소프트웨어로만 그릴 수 있으면 만들기가 실패하고 탭이 숨는다.
 * - 움직일 때만 그린다(노트북 전지): 돌리기 · 확대 중 · 자동 돌기 · 빛 흐름 · 고르기 · 크기 바뀜.
 *   탭이 안 보이면 브라우저가 고리를 멈춘다. 그린 장면 수를 1초마다 세어 onFps 로 알린다(측정용).
 * - 자리는 키 해시(layout.ts 의 positionFor)라 같은 항목은 늘 같은 자리다.
 * - dispose() 가 고리 · 관찰자 · 돌리기 · 껍데기 · 점 · 이름표 · renderer(WebGL 문맥 놓기까지)를 모두 정리한다.
 * - 이 파일은 탭을 열 때만 받는 따로 묶음의 들머리다. 빌드하면 들머리의 export 는 사라지므로, 탭은
 *   'foms:brain3d-scene' 문서 사건을 쏘아 만드는 함수(create)를 받아 간다.
 */
import type { Display } from '../lib/types';
import * as labelsPart from './labels';
import * as L from './layout';
import * as nodesPart from './nodes';
import * as shellPart from './shell';
import type { Camera, Controls, OrbitControlsMaker, Renderer, Scene, Three, Vector3 } from './three-types';
import type { Link, Named, PointRow, Projected } from './types';

const PICK_RADIUS_PX = 14;
const CLICK_MOVE_PX = 5;

export interface SceneOptions {
  items: Array<PointRow & { layer?: string }>;
  display?: Display;
  reduced?: boolean;
  onPick: (idx: number) => void;
  onFps?: (fps: number) => void;
}

export interface Stage {
  /** 고르기 — idx -1 = 해제. lit = 이웃 번호, named = 이름표(첫째 = 고른 항목). */
  select(idx: number, lit: number[], links: Link[], named: Named[]): void;
  setAutoRotate(on: boolean): void;
  rendererName(): string;
  screenOf(idx: number): Projected | null;
  dispose(): void;
}

/** 'foms:brain3d-scene' 사건에 실어 보내는 빈 그릇. */
export interface SceneAsk {
  create?: typeof create;
}

/** 다시 그려야 하는지. */
interface Paint {
  dirty: boolean;
}

interface Parts {
  shell: shellPart.ShellPart;
  pos: Float32Array;
  nodes: nodesPart.Nodes;
  labels: labelsPart.Labels;
}

interface Rig {
  renderer: Renderer;
  scene: Scene;
  camera: Camera;
  controls: Controls;
}

function makeRig(THREE: Three, OrbitControls: OrbitControlsMaker, canvasHost: Element, reduced?: boolean): Rig {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance',
                                             failIfMajorPerformanceCaveat: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setClearColor(0x000000, 0);
  canvasHost.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(36, 1, 0.05, 50);
  camera.position.set(3.0, 0.9, 1.25);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0, -0.1, -0.06);
  controls.enableDamping = true;
  controls.minDistance = 1.1;
  controls.maxDistance = 7;
  controls.autoRotate = !reduced;
  controls.autoRotateSpeed = 0.45;
  controls.update();
  return { renderer: renderer, scene: scene, camera: camera, controls: controls };
}

function makeParts(THREE: Three, scene: Scene, svg: Element, opts: SceneOptions): Parts {
  const shell = shellPart.create(THREE, {});
  scene.add(shell.group);
  const pos = L.layoutAll(opts.items.map(function (it) { return { key: it.key, type: it.type, layer: it.layer }; }));
  const nodes = nodesPart.create(THREE, scene, { items: opts.items, pos: pos, display: opts.display });
  return { shell: shell, pos: pos, nodes: nodes, labels: labelsPart.create(svg) };
}

/** 점 번호 → 칸 기준 화면 자리(px). 카메라 뒤면 null. */
function projector(v: Vector3, pos: Float32Array, camera: Camera, host: Element): (i: number) => Projected | null {
  return function (i: number): Projected | null {
    v.set(pos[i * 3]!, pos[i * 3 + 1]!, pos[i * 3 + 2]!).project(camera);
    if (v.z > 1) return null;
    return { x: (v.x * 0.5 + 0.5) * host.clientWidth, y: (-v.y * 0.5 + 0.5) * host.clientHeight, depth: v.z };
  };
}

/** 누른 자리에서 가장 가까운 점(화면 거리 — 레이캐스트 대신 투영, 5천 개도 1ms 안). */
function pickAt(count: number, project: (i: number) => Projected | null, px: number, py: number): number {
  let best = -1;
  let bestD = PICK_RADIUS_PX * PICK_RADIUS_PX;
  let bestDepth = 2;
  for (let i = 0; i < count; i++) {
    const p = project(i);
    if (!p) continue;
    const d = (p.x - px) * (p.x - px) + (p.y - py) * (p.y - py);
    if (d < bestD - 4 || (Math.abs(d - bestD) <= 4 && p.depth < bestDepth)) {
      best = i; bestD = d; bestDepth = p.depth;
    }
  }
  return best;
}

/** 끌지 않고 누른 것만 알린다. 돌려주는 함수가 듣개를 뗀다. */
function watchClicks(canvas: HTMLElement, clicked: (px: number, py: number) => void): () => void {
  let down: { x: number; y: number } | null = null;
  function onDown(e: PointerEvent): void { down = { x: e.clientX, y: e.clientY }; }
  function onUp(e: PointerEvent): void {
    if (!down) return;
    const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y);
    down = null;
    if (moved > CLICK_MOVE_PX) return;
    const r = canvas.getBoundingClientRect();
    clicked(e.clientX - r.left, e.clientY - r.top);
  }
  canvas.addEventListener('pointerdown', onDown);
  canvas.addEventListener('pointerup', onUp);
  return function (): void {
    canvas.removeEventListener('pointerdown', onDown);
    canvas.removeEventListener('pointerup', onUp);
  };
}

function watchSize(rig: Rig, canvasHost: Element, svg: Element, paint: Paint): ResizeObserver {
  function resize(): void {
    const w = canvasHost.clientWidth || 1;
    const h = canvasHost.clientHeight || 1;
    rig.renderer.setSize(w, h, false);
    svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
    rig.camera.aspect = w / h;
    rig.camera.updateProjectionMatrix();
    paint.dirty = true;
  }
  const ro = new ResizeObserver(resize);
  ro.observe(canvasHost);
  resize();
  return ro;
}

function runLoop(rig: Rig, parts: Parts, project: (i: number) => Projected | null, paint: Paint, opts: SceneOptions): void {
  let frames = 0;
  let lastFps = performance.now();
  const start = performance.now();
  rig.renderer.setAnimationLoop(function () {
    const moving = rig.controls.update();
    const flowing = parts.nodes.flowing();
    if (!(paint.dirty || moving || flowing || rig.controls.autoRotate)) return;
    paint.dirty = false;
    parts.nodes.update((performance.now() - start) / 1000);
    rig.renderer.render(rig.scene, rig.camera);
    parts.labels.update(project);
    frames++;
    const now = performance.now();
    if (now - lastFps >= 1000) {
      if (opts.onFps) opts.onFps((frames * 1000) / (now - lastFps));
      frames = 0;
      lastFps = now;
    }
  });
}

function rendererName(renderer: Renderer): string {
  const gl = renderer.getContext();
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  return String(ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER));
}

function release(rig: Rig, parts: Parts, ro: ResizeObserver, offClicks: () => void): void {
  rig.renderer.setAnimationLoop(null);
  ro.disconnect();
  offClicks();
  rig.controls.dispose();
  parts.labels.clear();
  parts.nodes.dispose();
  rig.scene.remove(parts.shell.group);
  parts.shell.dispose();
  rig.renderer.dispose();
  rig.renderer.forceContextLoss();
  rig.renderer.domElement.remove();
}

export function create(THREE: Three, OrbitControls: OrbitControlsMaker, host: Element, opts: SceneOptions): Stage {
  const canvasHost = host.querySelector('[data-brain3d-canvas]')!;
  const svg = host.querySelector('[data-brain3d-labels]')!;
  const rig = makeRig(THREE, OrbitControls, canvasHost, opts.reduced);
  const parts = makeParts(THREE, rig.scene, svg, opts);
  const paint: Paint = { dirty: true };
  rig.controls.addEventListener('change', function () { paint.dirty = true; });
  rig.controls.addEventListener('start', function () { rig.controls.autoRotate = false; });
  const ro = watchSize(rig, canvasHost, svg, paint);
  const project = projector(new THREE.Vector3(), parts.pos, rig.camera, canvasHost);
  const offClicks = watchClicks(rig.renderer.domElement, function (px, py) {
    opts.onPick(pickAt(opts.items.length, project, px, py));
  });
  runLoop(rig, parts, project, paint, opts);

  return {
    select: function (idx: number, lit: number[], links: Link[], named: Named[]): void {
      parts.nodes.select(idx, lit, links, !opts.reduced);
      parts.shell.setDim(idx >= 0);
      parts.labels.set(named[0] || null, named.slice(1));
      paint.dirty = true;
    },
    setAutoRotate: function (on: boolean): void { rig.controls.autoRotate = !!on && !opts.reduced; paint.dirty = true; },
    rendererName: function (): string { return rendererName(rig.renderer); },
    screenOf: project,
    dispose: function (): void { release(rig, parts, ro, offClicks); }
  };
}

document.addEventListener('foms:brain3d-scene', function (event) {
  (event as CustomEvent<SceneAsk>).detail.create = create;
});

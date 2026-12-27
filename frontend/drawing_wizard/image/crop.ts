/** 올린 그림을 화면에서 자른다. 어두운 틀을 씌우고, 고른 부분만 새 그림으로 올려 바꿔 끼운다. */
import { reasonText } from '../../shell/api';
import type { ImageObject, Sheet } from '../core/types';

type SheetObject = NonNullable<Sheet['objects']>[number];
/** 자를 부분. 그림 틀 안의 자리다. */
interface Cut { x: number; y: number; w: number; h: number }
interface UploadAnswer { status: number; data?: { success?: boolean; message?: unknown; data?: { key?: string } } | null }

/** 마법사 창구(`core/core.ts`) 가운데 자르기가 쓰는 것. */
export interface CropCore {
  readonly stageW: number;
  readonly stageH: number;
  on(name: string, listener: () => void): void;
  canSave(): boolean;
  selectedId(): string | null | undefined;
  find(id: string): SheetObject | null | undefined;
  image(id: string): CanvasImageSource | null | undefined;
  layer(): Konva.Layer | null | undefined;
  select(ids: string[]): void;
  zoom(): number;
  upload(file: File, options: { noTrim: boolean }): Promise<UploadAnswer>;
  applyCrop(id: string, image: { key: string; width: number; height: number }, cut: Cut): boolean;
  toast(text: string): void;
}

/** 자르고 있는 그림과 그 위에 씌운 틀. */
interface Crop {
  id: string;
  o: ImageObject;
  wrap: Konva.Group;
  box: Konva.Rect;
  tr: Konva.Transformer;
  /** 틀 밖을 어둡게 덮는 위 · 아래 · 왼쪽 · 오른쪽 조각. */
  shades: Konva.Rect[];
  W: number;
  H: number;
}

const MIN = 8; // 틀 최소 변(논리 px)
let crop: Crop | null = null;
/** `initCrop` 이 넣는다. */
let core!: CropCore;
let bar!: HTMLElement;
let applyBtn: HTMLButtonElement | null = null;
let busy = false;

function clamp(v: number, lo: number, hi: number): number { return Math.max(lo, Math.min(hi, v)); }

/* 틀 밖 네 조각을 어둡게 — 그림 틀(0..W × 0..H) 안에서 상자 둘레만 덮는다. */
function layoutShades(at: Crop): void {
  const b = at.box, x = b.x(), y = b.y(), w = b.width(), h = b.height(), W = at.W, H = at.H;
  const parts: [number, number, number, number][] = [[0, 0, W, y], [0, y + h, W, H - y - h], [0, y, x, h], [x + w, y, W - x - w, h]];
  parts.forEach(function ([left, top, width, height], i) {
    at.shades[i]!.setAttrs({ x: left, y: top, width: Math.max(0, width), height: Math.max(0, height) });
  });
  placeBar();
}

/* 손잡이로 늘린 배율을 치수로 옮기고 그림 틀 밖으로 못 나가게 막는다. */
function normalizeBox(at: Crop): void {
  const b = at.box;
  let x = b.x(), y = b.y(), w = b.width() * b.scaleX(), h = b.height() * b.scaleY();
  if (w < 0) { x += w; w = -w; }
  if (h < 0) { y += h; h = -h; }
  const x2 = clamp(x + w, 0, at.W), y2 = clamp(y + h, 0, at.H);
  x = clamp(x, 0, at.W - MIN); y = clamp(y, 0, at.H - MIN);
  b.setAttrs({ x: x, y: y, width: Math.max(MIN, x2 - x), height: Math.max(MIN, y2 - y), scaleX: 1, scaleY: 1 });
  layoutShades(at);
}

function onDrag(at: Crop): void {
  const b = at.box;
  b.x(clamp(b.x(), 0, at.W - b.width()));
  b.y(clamp(b.y(), 0, at.H - b.height()));
  layoutShades(at);
}

function placeBar(): void {
  if (!crop) { return; }
  const stage = crop.wrap.getStage() as Konva.Stage & { container(): HTMLElement };
  const anno = stage.container().getBoundingClientRect();
  const r = crop.box.getClientRect(), z = core.zoom();
  let left = anno.left + r.x * z, top = anno.top + r.y * z - bar.offsetHeight - 10;
  if (top < 8) { top = anno.top + (r.y + r.height) * z + 10; }
  bar.style.left = clamp(left, 8, Math.max(8, window.innerWidth - bar.offsetWidth - 8)) + 'px';
  bar.style.top = clamp(top, 8, Math.max(8, window.innerHeight - bar.offsetHeight - 8)) + 'px';
}

/* 자르기 틀 무리. 그림과 같은 자리에 같은 만큼 돌려 놓는다. 누른 일이 그림판의 고르기로 새지 않게 막는다. */
function buildOverlay(id: string, o: ImageObject, layer: Konva.Layer): Crop {
  const W = Number(o.w) || 1, H = Number(o.h) || 1;
  const wrap = new Konva.Group({ name: 'dws-crop' });
  const cover = new Konva.Rect({ x: 0, y: 0, width: core.stageW, height: core.stageH, fill: 'rgba(0,0,0,0.001)' });
  const group = new Konva.Group({ x: Number(o.x) || 0, y: Number(o.y) || 0, rotation: Number(o.rotation) || 0 });
  const shades = [0, 1, 2, 3].map(function () { return new Konva.Rect({ fill: 'rgba(0,0,0,0.5)', listening: false }); });
  const box = new Konva.Rect({
    x: 0, y: 0, width: W, height: H, draggable: true,
    fill: 'rgba(0,0,0,0.001)', stroke: '#ffffff', strokeWidth: 1, dash: [6, 4], strokeScaleEnabled: false
  });
  const tr = new Konva.Transformer({
    nodes: [box], rotateEnabled: false, keepRatio: false, flipEnabled: false, ignoreStroke: true,
    enabledAnchors: ['top-left', 'top-center', 'top-right', 'middle-right', 'bottom-right', 'bottom-center', 'bottom-left', 'middle-left'],
    anchorSize: 10, anchorStroke: '#1c62d6', anchorFill: '#ffffff', borderStroke: '#1c62d6', borderStrokeWidth: 1.5,
    shiftBehavior: 'default'   // Shift 누르는 동안 비율 고정(포토샵)
  });
  shades.forEach(function (r) { group.add(r); });
  group.add(box);
  wrap.add(cover); wrap.add(group); wrap.add(tr);
  wrap.on('mousedown pointerdown touchstart click tap dblclick dbltap', function (e) { e.cancelBubble = true; });
  const made: Crop = { id: id, o: o, wrap: wrap, box: box, tr: tr, shades: shades, W: W, H: H };
  box.on('dragmove', function () { onDrag(made); });
  box.on('transform transformend', function () { normalizeBox(made); });
  box.on('dblclick dbltap', apply);
  cover.on('dblclick dbltap', apply);
  layer.add(wrap);
  wrap.moveToTop();
  return made;
}

/** 고른 그림. 자를 수 없으면 까닭을 알리고 null 을 준다. */
function pickImage(): { id: string; o: ImageObject } | null {
  const id = core.selectedId(), o = id ? core.find(id) : null;
  if (!id || !o || o.type !== 'image' || !o.key) { core.toast('자를 그림 하나를 먼저 고르세요.'); return null; }
  if (o.locked) { core.toast('잠긴 그림은 자를 수 없습니다.'); return null; }
  if (!core.image(id)) { core.toast('그림을 불러오는 중입니다. 잠시 뒤 다시 눌러 주세요.'); return null; }
  return { id: id, o: o };
}

function start(): void {
  if (crop || busy || !core.canSave()) { return; }
  const picked = pickImage(), layer = picked && core.layer();
  if (!picked || !layer) { return; }
  core.select([]);
  crop = buildOverlay(picked.id, picked.o, layer);
  bar.hidden = false;
  layoutShades(crop);
  layer.batchDraw();
}

function close(): void {
  if (!crop) { return; }
  const layer = crop.wrap.getLayer();
  crop.tr.destroy();
  crop.wrap.destroy();
  if (layer) { layer.batchDraw(); }
  crop = null;
  bar.hidden = true;
}

function cancel(): void {
  if (!crop) { return; }
  const id = crop.id;
  close();
  core.select([id]);
}

/** 고른 부분을 원본 크기로 잘라 그린다. `src` 는 화면에 보이는 그대로라 뒤집은 그림이면 뒤집혀 있다. */
function cutCanvas(src: HTMLImageElement | HTMLCanvasElement, o: ImageObject, b: Cut): HTMLCanvasElement {
  const sw = ('naturalWidth' in src && src.naturalWidth) || src.width, sh = ('naturalHeight' in src && src.naturalHeight) || src.height;
  const kx = sw / (Number(o.w) || 1), ky = sh / (Number(o.h) || 1);
  const sx = Math.round(b.x * kx), sy = Math.round(b.y * ky);
  const cw = Math.max(1, Math.min(sw - sx, Math.round(b.w * kx))), ch = Math.max(1, Math.min(sh - sy, Math.round(b.h * ky)));
  const cv = document.createElement('canvas');
  cv.width = cw; cv.height = ch;
  cv.getContext('2d')!.drawImage(src, sx, sy, cw, ch, 0, 0, cw, ch);
  return cv;
}

function setBusy(on: boolean): void {
  busy = on;
  if (applyBtn) { applyBtn.disabled = on; }
}

/** 틀을 움직이지 않아 자를 것이 없는가. */
function isWhole(at: Crop, b: Cut): boolean {
  return b.x < 0.5 && b.y < 0.5 && Math.abs(b.w - at.W) < 0.5 && Math.abs(b.h - at.H) < 0.5;
}

/** 자른 그림을 올리고 바꿔 끼운다. */
function uploadCut(id: string, file: File, size: { width: number; height: number }, b: Cut): void {
  core.upload(file, { noTrim: true }).then(function (r) {
    setBusy(false);
    const key = r.data && r.data.data && r.data.data.key;
    if (r.status !== 200 || !r.data || !r.data.success || !key) {
      core.toast(reasonText(r.data && r.data.message) || '자르기에 실패했습니다.');
      return;
    }
    close();
    if (core.applyCrop(id, { key: key, width: size.width, height: size.height }, b)) { core.toast('그림을 잘랐습니다. 되돌리려면 Ctrl+Z'); }
  }).catch(function (err: unknown) {
    setBusy(false);
    console.warn('[dws] crop image', err);
    core.toast('자르기 오류');
  });
}

function apply(): void {
  if (!crop || busy) { return; }
  const b = { x: crop.box.x(), y: crop.box.y(), w: crop.box.width(), h: crop.box.height() };
  const id = crop.id, src = core.image(id);
  if (isWhole(crop, b)) { cancel(); return; }
  if (!src) { cancel(); core.toast('그림을 찾지 못했습니다.'); return; }
  const isJpeg = /\.jpe?g$/i.test(String(crop.o.key));
  const cv = cutCanvas(src as HTMLImageElement | HTMLCanvasElement, crop.o, b);
  setBusy(true);
  cv.toBlob(function (blob) {
    if (!blob) { setBusy(false); core.toast('자르기에 실패했습니다.'); return; }
    const name = 'crop-' + Date.now() + (isJpeg ? '.jpg' : '.png');
    uploadCut(id, new File([blob], name, { type: blob.type }), cv, b);
  }, isJpeg ? 'image/jpeg' : 'image/png', 0.92);
}

function isTyping(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));
}

/** 자르는 동안에는 다른 마법사 단축키를 막는다. Ctrl+S 도 막아 자르기 전 그림이 저장되지 않게 한다. */
function onKey(e: KeyboardEvent): void {
  if (!crop || (e.key !== 'Escape' && isTyping(e.target))) { return; }   // 오른쪽 칸에 글을 쓰는 중이면 그대로 둔다
  if (['Enter', 'Escape', 'Delete', 'Backspace'].includes(e.key) || e.ctrlKey || e.metaKey) { e.preventDefault(); }
  if (e.key === 'Enter') { apply(); }
  else if (e.key === 'Escape') { cancel(); }
  e.stopImmediatePropagation();
}

export function initCrop(given: CropCore): void {
  const barEl = document.getElementById('dws-crop-bar');
  const btn = document.getElementById('dws-mt-crop');
  if (!barEl || !btn) { return; }
  core = given;
  bar = barEl;
  applyBtn = document.getElementById('dws-crop-apply') as HTMLButtonElement | null;
  btn.addEventListener('click', start);
  if (applyBtn) { applyBtn.addEventListener('click', apply); }
  const cancelBtn = document.getElementById('dws-crop-cancel');
  if (cancelBtn) { cancelBtn.addEventListener('click', cancel); }
  window.addEventListener('keydown', onKey, true);
  window.addEventListener('resize', placeBar);
  window.addEventListener('scroll', placeBar, true);
  core.on('sheet', close);   // 다른 시트로 가면 틀을 걷는다
  core.on('render', function () { if (crop && !core.find(crop.id)) { close(); } });   // 그림이 사라졌으면 걷는다
}

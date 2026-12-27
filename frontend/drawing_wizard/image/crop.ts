// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 그림 다듬기 — image-crop. */

const MIN = 8; // 틀 최소 변(논리 px)
let crop = null; // { id, o, wrap, group, box, tr, shades[4], W, H }
let core = null;
let bar = null;
let applyBtn = null;
let busy = false;

function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

/* 틀 밖 네 조각을 어둡게 — 그림 틀(0..W × 0..H) 안에서 상자 둘레만 덮는다. */
function layoutShades() {
  const b = crop.box, x = b.x(), y = b.y(), w = b.width(), h = b.height(), W = crop.W, H = crop.H;
  const parts = [[0, 0, W, y], [0, y + h, W, H - y - h], [0, y, x, h], [x + w, y, W - x - w, h]];
  crop.shades.forEach(function (r, i) {
    r.setAttrs({ x: parts[i][0], y: parts[i][1], width: Math.max(0, parts[i][2]), height: Math.max(0, parts[i][3]) });
  });
  placeBar();
}

/* 손잡이로 늘린 배율을 치수로 옮기고 그림 틀 밖으로 못 나가게 막는다. */
function normalizeBox() {
  const b = crop.box;
  let x = b.x(), y = b.y(), w = b.width() * b.scaleX(), h = b.height() * b.scaleY();
  if (w < 0) { x += w; w = -w; }
  if (h < 0) { y += h; h = -h; }
  const x2 = clamp(x + w, 0, crop.W), y2 = clamp(y + h, 0, crop.H);
  x = clamp(x, 0, crop.W - MIN); y = clamp(y, 0, crop.H - MIN);
  b.setAttrs({ x: x, y: y, width: Math.max(MIN, x2 - x), height: Math.max(MIN, y2 - y), scaleX: 1, scaleY: 1 });
  layoutShades();
}

function onDrag() {
  const b = crop.box;
  b.x(clamp(b.x(), 0, crop.W - b.width()));
  b.y(clamp(b.y(), 0, crop.H - b.height()));
  layoutShades();
}

function placeBar() {
  if (!bar || !crop) { return; }
  const anno = crop.wrap.getStage().container().getBoundingClientRect();
  const r = crop.box.getClientRect(), z = core.zoom();
  let left = anno.left + r.x * z, top = anno.top + r.y * z - bar.offsetHeight - 10;
  if (top < 8) { top = anno.top + (r.y + r.height) * z + 10; }
  bar.style.left = clamp(left, 8, Math.max(8, window.innerWidth - bar.offsetWidth - 8)) + 'px';
  bar.style.top = clamp(top, 8, Math.max(8, window.innerHeight - bar.offsetHeight - 8)) + 'px';
}

/* 자르기 틀 무리 — 그림과 같은 자리·돌림. 클릭은 마법사 스테이지 처리(선택 · 끌어 고르기)로 새지 않게 막는다. */
function buildOverlay(o, layer) {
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
  box.on('dragmove', onDrag);
  box.on('transform transformend', normalizeBox);
  box.on('dblclick dbltap', apply);
  cover.on('dblclick dbltap', apply);
  layer.add(wrap);
  wrap.moveToTop();
  return { wrap: wrap, group: group, box: box, tr: tr, shades: shades, W: W, H: H };
}

export function start() {
  if (!core || crop || busy || !core.canSave()) { return; }
  const id = core.selectedId(), o = id ? core.find(id) : null;
  if (!o || o.type !== 'image' || !o.key) { core.toast('자를 그림 하나를 먼저 고르세요.'); return; }
  if (o.locked) { core.toast('잠긴 그림은 자를 수 없습니다.'); return; }
  if (!core.image(id)) { core.toast('그림을 불러오는 중입니다. 잠시 뒤 다시 눌러 주세요.'); return; }
  const layer = core.layer();
  if (!layer) { return; }
  core.select([]);
  crop = buildOverlay(o, layer);
  crop.id = id; crop.o = o;
  bar.hidden = false;
  layoutShades();
  layer.batchDraw();
}

function close() {
  if (!crop) { return; }
  const layer = crop.wrap.getLayer();
  crop.tr.destroy();
  crop.wrap.destroy();
  if (layer) { layer.batchDraw(); }
  crop = null;
  bar.hidden = true;
}

export function cancel() {
  if (!crop) { return; }
  const id = crop.id;
  close();
  core.select([id]);
}

/* 화면에 보이는 그대로(뒤집기 포함 — core.image 는 뒤집은 원본 해상도 캔버스) 고른 부분을 잘라 그린다. */
function cutCanvas(src, o, b) {
  const sw = src.naturalWidth || src.width, sh = src.naturalHeight || src.height;
  const kx = sw / (Number(o.w) || 1), ky = sh / (Number(o.h) || 1);
  const sx = Math.round(b.x * kx), sy = Math.round(b.y * ky);
  const cw = Math.max(1, Math.min(sw - sx, Math.round(b.w * kx))), ch = Math.max(1, Math.min(sh - sy, Math.round(b.h * ky)));
  const cv = document.createElement('canvas');
  cv.width = cw; cv.height = ch;
  cv.getContext('2d').drawImage(src, sx, sy, cw, ch, 0, 0, cw, ch);
  return cv;
}

function apply() {
  if (!crop || busy) { return; }
  const b = { x: crop.box.x(), y: crop.box.y(), w: crop.box.width(), h: crop.box.height() };
  const id = crop.id, o = crop.o, src = core.image(id);
  if (b.x < 0.5 && b.y < 0.5 && Math.abs(b.w - crop.W) < 0.5 && Math.abs(b.h - crop.H) < 0.5) { cancel(); return; }   // 그대로면 할 일 없음
  if (!src) { cancel(); core.toast('그림을 찾지 못했습니다.'); return; }
  const jpeg = /\.jpe?g$/i.test(String(o.key));
  const cv = cutCanvas(src, o, b);
  busy = true;
  if (applyBtn) { applyBtn.disabled = true; }
  function done() { busy = false; if (applyBtn) { applyBtn.disabled = false; } }
  cv.toBlob(function (blob) {
    if (!blob) { done(); core.toast('자르기에 실패했습니다.'); return; }
    const name = 'crop-' + Date.now() + (jpeg ? '.jpg' : '.png');
    core.upload(new File([blob], name, { type: blob.type }), { noTrim: true }).then(function (r) {
      done();
      const data = r && r.data && r.data.data;
      if (r.status !== 200 || !r.data || !r.data.success || !data || !data.key) {
        core.toast((r && r.data && r.data.message) || '자르기에 실패했습니다.');
        return;
      }
      close();
      if (core.applyCrop(id, { key: data.key, width: cv.width, height: cv.height }, b)) { core.toast('그림을 잘랐습니다. 되돌리려면 Ctrl+Z'); }
    }).catch(function (err) {
      done();
      console.warn('[dws] crop image', err);
      core.toast('자르기 오류');
    });
  }, jpeg ? 'image/jpeg' : 'image/png', 0.92);
}

/* 자르는 동안 키는 여기서 끝낸다 — Enter 적용 · Esc 취소, 나머지 마법사 단축키는 막는다(Ctrl+S 저장 포함 — 자르기 전 상태 저장을 피함). */
function onKey(e) {
  if (!crop) { return; }
  const t = e.target, typing = !!(t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)));
  if (typing && e.key !== 'Escape') { return; }   // 오른쪽 칸에 글 쓰는 중이면 그대로 둔다
  if (e.key === 'Enter') { e.preventDefault(); apply(); }
  else if (e.key === 'Escape') { e.preventDefault(); cancel(); }
  else if (e.key === 'Delete' || e.key === 'Backspace' || e.ctrlKey || e.metaKey) { e.preventDefault(); }
  e.stopImmediatePropagation();
}

function init() {
  bar = document.getElementById('dws-crop-bar');
  const btn = document.getElementById('dws-mt-crop');
  if (!bar || !btn) { return; }
  applyBtn = document.getElementById('dws-crop-apply');
  btn.addEventListener('click', start);
  if (applyBtn) { applyBtn.addEventListener('click', apply); }
  const cancelBtn = document.getElementById('dws-crop-cancel');
  if (cancelBtn) { cancelBtn.addEventListener('click', cancel); }
  window.addEventListener('keydown', onKey, true);
  window.addEventListener('resize', placeBar);
  window.addEventListener('scroll', placeBar, true);
  core = window.FomsWizardCore;   // wizard.js 가 먼저 DOMContentLoaded 에서 연다(스크립트 순서)
  if (!core) { return; }
  core.on('sheet', close);   // 다른 시트로 가면 틀을 걷는다
  core.on('render', function () { if (crop && !core.find(crop.id)) { close(); } });   // 그림이 사라졌으면 걷는다
}

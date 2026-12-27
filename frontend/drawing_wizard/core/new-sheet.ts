// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 새 시트와 자재 자리표 만들기. */
import { markDirty } from './backup';
import { PRESETS, PRESET_RIGHT_EDGE, PRESET_ROW_LEFT, PRESET_ROW_RIGHT, PRESET_TOP_Y, UI } from './config';
import { currentSheet, recordUndo } from './history';
import { canSave } from './load';
import { partFormBoxes } from './part-arrange';
import { isFiniteNum, loadPreferredTextSize, normalizeRotation, rid, sizeOrDefault } from './rules';
import { cloneForm } from './saved-shape';
import { nodeById, rebuildAnno, selectById } from './selection';
import { startEditText } from './text-edit';
import { measureRunWidth } from './text-runs';
import { toast } from './toast';

export function newSheet(name, d) {
  const form = cloneForm(d);
  form.bom_row = '1';   // 자재표 줄은 새 자리에 깔았다 — 열 때 다시 옮기지 않는다(moveBomRowTop)
  return { id: rid('s-'), name: name, form: form, objects: seedPresetObjects(), presets_seeded: true };
}

export function seedPresetObjects() {
  // 왼쪽 빈칸은 현장 사진 자리, 오른쪽 위는 발주 리스트 칸 — 자리표 한 줄을 맨 위, 칸 앞에 붙여 깐다.
  const kinds = Object.keys(PRESETS), size = loadPreferredTextSize();
  const objs = kinds.map(function (kind) {
    return {
      id: rid('o-'), type: 'text', x: 0, y: PRESET_TOP_Y, w: 1,
      text: PRESETS[kind] + '\n', size: size, color: '#000000', bold: false, align: 'left', rotation: 0, autoWidth: true
    };
  });
  const boxes = objs.map(bomTextBox), xs = bomRowXs(boxes) || bomRowXs(boxes, true);
  objs.forEach(function (o, i) { o.x = xs[i]; });
  return objs;
}

/** 글자 상자 폭 · 높이(가장 긴 줄 폭 · 줄 수 × 1.25) — Konva 와 같은 measureText, 못 재면 글자 수로 어림. */
function bomTextBox(o) {
  const size = sizeOrDefault(o.size), rows = String(o.text || '').replace(/\n$/, '').split('\n');
  const w = Math.max.apply(null, rows.map(function (r) {
    try { return measureRunWidth(r, size, !!o.bold); } catch (e) { return r.length * size * 0.62; }
  }));
  return { w: Math.ceil(w) + 4, h: Math.round(rows.length * size * 1.25), size: size };
}

/** 자재표 줄 x 들 — 오른쪽 끝 PRESET_ROW_RIGHT, 칸 사이 글자 크기 × 3(넘치면 24 까지 줄인다). 그래도 넘치면 null,
    force = 넘쳐도 왼쪽 끝(PRESET_ROW_LEFT)부터 24 간격으로. */
function bomRowXs(boxes, force) {
  if (!boxes.length) { return []; }
  const size = Math.max.apply(null, boxes.map(function (b) { return b.size; })), wsum = boxes.reduce(function (a, b) { return a + b.w; }, 0);
  let n = boxes.length - 1, room = PRESET_ROW_RIGHT - PRESET_ROW_LEFT - wsum, gap = n ? Math.min(size * 3, room / n) : 0;
  let x = PRESET_ROW_RIGHT - wsum - gap * n;
  if (n ? gap < 24 : x < PRESET_ROW_LEFT) {
    if (!force) { return null; }
    gap = 24;
    x = PRESET_ROW_LEFT;
  }
  return boxes.map(function (b) { const at = Math.round(x); x += b.w + gap; return at; });
}

/** 이미 쓴 V1 시트의 자재표([SR] · [EP] · [DOOR] · [옷봉] · [마이다] 머리글 글자 — 치수를 적은 것도)를 맨 위 줄로 옮긴다(11-03 사용자 '둘 다').
    시트마다 한 번(form.bom_row). 옮길 자리에 다른 그림 · 글 · 도형이 걸리거나 줄이 안 들어가면 완성된 도면을 망치지 않게 그대로 둔다.
    V2 로 정리한 시트(v2_layout)는 V2 배치가 놓으니 건드리지 않는다. 옮기면 true. */
export function moveBomRowTop(sheet) {
  const form = sheet.form || (sheet.form = {});
  if (form.bom_row === '1' || form.v2_layout || UI === 'v2') { return false; }
  const labels = Object.keys(PRESETS).map(function (k) { return PRESETS[k]; });
  function kindOf(o) {
    if (!o || o.type !== 'text' || o.locked || normalizeRotation(o.rotation)) { return -1; }
    return labels.indexOf(String(o.text || '').split('\n')[0].trim());
  }
  const boms = (sheet.objects || []).filter(function (o) { return kindOf(o) >= 0; })
    .sort(function (a, b) { return (kindOf(a) - kindOf(b)) || (a.x - b.x); });
  if (!boms.length) { form.bom_row = '1'; return false; }
  const boxes = boms.map(bomTextBox), xs = bomRowXs(boxes);
  if (!xs) { return false; }
  const target = boms.map(function (o, i) { return { x: xs[i], y: PRESET_TOP_Y, w: boxes[i].w, h: boxes[i].h }; });
  let others = (sheet.objects || []).filter(function (o) { return boms.indexOf(o) < 0; }).map(bomObjBox);
  if (others.some(function (r) { return !r; })) { return false; }   // 크기를 모르는 것(돌린 그림 등)이 있으면 손대지 않는다
  others = others.concat(partFormBoxes(sheet));
  if (target.some(function (t) { return others.some(function (r) { return t.x < r.x + r.w && r.x < t.x + t.w && t.y < r.y + r.h && r.y < t.y + t.h; }); })) { return false; }
  const moved = boms.some(function (o, i) { return o.x !== target[i].x || o.y !== target[i].y; });
  boms.forEach(function (o, i) { o.x = target[i].x; o.y = target[i].y; });
  form.bom_row = '1';
  return moved;
}

/** 객체 상자(돌리지 않은 것만 — 돌렸으면 null): 글자 = bomTextBox, 선 · 화살표 · 펜 = 점들, 타원 = 가운데 기준, 그림 · 네모 = x y w h. */
function bomObjBox(o) {
  if (normalizeRotation(o.rotation)) { return null; }
  if (o.type === 'text') { const t = bomTextBox(o); return { x: o.x, y: o.y, w: t.w, h: t.h }; }
  if (o.points && o.points.length >= 2) {
    const xs = [], ys = [];
    for (let i = 0; i + 1 < o.points.length; i += 2) { xs.push(o.points[i] + (o.x || 0)); ys.push(o.points[i + 1] + (o.y || 0)); }
    const x0 = Math.min.apply(null, xs), y0 = Math.min.apply(null, ys);
    return { x: x0, y: y0, w: Math.max.apply(null, xs) - x0 + 1, h: Math.max.apply(null, ys) - y0 + 1 };
  }
  if (o.type === 'ellipse') { return { x: o.x - (o.w || 0) / 2, y: o.y - (o.h || 0) / 2, w: o.w || 0, h: o.h || 0 }; }
  return isFiniteNum(o.w) && isFiniteNum(o.h) ? { x: o.x, y: o.y, w: o.w, h: o.h } : null;
}

/** 라벨만 있고 아직 내용을 안 쓴 프리셋 텍스트(자리표)인가. */
export function isPresetPlaceholder(o) {
  if (!o || o.type !== 'text' || o.locked) { return false; }
  const t = String(o.text || '').replace(/\n$/, '');
  return Object.keys(PRESETS).some(function (k) { return PRESETS[k] === t; });
}

/** 프리셋 텍스트를 새 텍스트 객체로 캔버스에 삽입하고 편집 모드 진입(플레인 문자열). 돌려주는 값 = 넣은 객체(못 넣으면 null).
    quiet = V2 [자재표 칸 넣기](v2AddPresets): 되돌리기 사본은 부른 쪽이 한 번 남기고, 고르지도 글 편집기를 열지도 않는다. */
export function insertPresetText(text, bold, quiet) {
  if (!canSave || !currentSheet()) { if (!quiet) { toast('제품을 선택해 도면을 먼저 시작하세요.'); } return null; }
  if (!quiet) { recordUndo(); }
  const n = currentSheet().objects.length;
  const o = {
    id: rid('o-'), type: 'text', x: 0, y: 95 + (n % 6) * 46, w: 1,
    text: String(text || ''), size: loadPreferredTextSize(), color: '#000000', bold: !!bold, align: 'left', rotation: 0, autoWidth: true
  };
  currentSheet().objects.push(o);
  rebuildAnno();
  // 왼쪽 빈칸은 현장 사진 자리 — 프리셋은 도면 오른쪽 끝에 붙여 넣는다(rebuild 가 o.w 를 자연폭으로 동기).
  o.x = Math.max(0, PRESET_RIGHT_EDGE - (o.w || 1));
  markDirty();
  rebuildAnno();
  if (quiet) { return o; }
  selectById(o.id);
  startEditText(nodeById[o.id], true);
  return o;
}

export function addPreset(kind) {
  const label = PRESETS[kind];
  if (!label) { return; }
  insertPresetText(label + '\n', false);   // 프리셋 라벨은 일반체(2026-10-12 사용자 결정)
}

// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 사람이 붙인 종류를 기억하고 비슷한 그림에 알리기. */
import { markDirty } from './backup';
import { API_BASE, CONFIG, ORDER_ID } from './config';
import { emitCore } from './core-events';
import { currentSheet, findObj, recordUndo } from './history';
import { canSave, products } from './load';
import { syncImageToolbar } from './mini-toolbar';
import { _annoImgCache } from './nodes';
import { partHatch, partTextH } from './part-label';
import { partThreshold, partWith, refreshPartBadges } from './part-pick';
import { isFiniteNum } from './rules';
import { sanitizePart } from './saved-shape';
import { nodeById } from './selection';
import { jsonFetch } from './server';
import { wiz } from './state';
import { toast } from './toast';

/** 그림 종류 기억(part-memory.js, 설계서 docs/plans/2026-10-26-drawing-part-memory-spec.md) — 저장 권한이 있을 때만 남긴다. */
export function initPartMemory() {
  if (!window.FomsPartMemory || !canSave) { return; }
  window.FomsPartMemory.init({
    base: API_BASE, orderId: ORDER_ID, fetch: jsonFetch, policy: CONFIG.part_memory || {},
    sheets: function () { return wiz.state.sheets || []; },
    imageFor: function (key) { const img = _annoImgCache[key]; return (img && img.complete && img.naturalWidth) ? img : null; }
  });
}

/** 그림 종류 기억: 사람이 고른 비슷한 그림이 있으면 그 종류를 따른다(판 표시 '.m', 1.5초 안에 답이 없으면 AI 짐작 그대로). */
export function memoryFollow(id, res) {
  const mem = window.FomsPartMemory, o = findObj(id);
  if (!mem || !res || !o) { return res; }
  try {   // 기억이 어떻게 실패해도 AI 짐작으로 이어 간다(분류 · 배치를 막지 않는다)
    return mem.follow(o, res).then(function (v) {
      if (!v) { return res; }
      mem.noteSim(id, v.sim);
      return partWith(res, { label: v.label, head: mem.memHead(res.head) });
    }, function () { return res; });
  } catch (e) { return res; }
}

function isMemPart(part) { return !!(window.FomsPartMemory && window.FomsPartMemory.isMem(part)); }

export function memoryLabelsChanged() { if (window.FomsPartMemory) { window.FomsPartMemory.labelsChanged(); } }

/** 사람이 한 장을 고르면: 이름표를 기억에 보내고, 같은 시트의 닮은 AI 이름표 그림을 같이 바꾼다(되돌리기 한 번에 이것만). */
export function memoryAfterUserLabel(o, label) {
  const mem = window.FomsPartMemory, s0 = currentSheet();
  if (!mem || !s0) { return; }
  memoryLabelsChanged();
  if (label === '미분류') { return; }
  mem.spread(s0, o, label).then(function (hits) {
    const s = currentSheet(), simById = {}, changed = [];
    if (!hits.length || s !== s0) { return; }   // 그 사이 시트를 옮겼으면 건드리지 않는다
    hits.forEach(function (h) {
      const x = findObj(h.id);
      simById[h.id] = h.sim;
      if (x && x.type === 'image' && x.part && x.part.src !== 'user' && x.part.label !== label) { changed.push(x); }
    });
    if (!changed.length) { return; }
    recordUndo();
    changed.forEach(function (x) {
      x.part = sanitizePart(partWith(x.part, { label: label, src: 'ai', head: mem.memHead(x.part.head) }));
      mem.noteSim(x.id, simById[x.id]);
    });
    markDirty();
    refreshPartBadges();
    if (wiz.selected) { const so = findObj(wiz.selected); if (so && so.type === 'image') { syncImageToolbar(so); } }
    toast('비슷한 그림 ' + changed.length + '장도 같이 바꿨어요 — ' + label + ' · 되돌리기 Ctrl+Z');
    // V2: 칸이 바뀌니 사람이 고른 것처럼 고정을 풀고 다시 배치한다(v2-shell labels 사건)
    emitCore('labels', { ids: changed.map(function (x) { return x.id; }), by: 'user' });
    memoryLabelsChanged();
  });
}

/** 그림 한 장의 치수 글자 높이(원본 픽셀) — 처음 한 번만 재고 key 로 기억한다. 못 재면 0. */
export function partTextOf(o, img) {
  if (typeof partTextH[o.key] !== 'number' && window.FomsPartTextSize) {
    const node = nodeById[o.id];
    const src = img || (node && node.image ? node.image() : null);
    if (src && (src.naturalWidth || src.width)) { partTextH[o.key] = window.FomsPartTextSize.fromImage(src); }
  }
  return partTextH[o.key] || 0;
}

export function sheetProductText(s) {
  const p = (s && isFiniteNum(s.product_index)) ? (products[s.product_index] || {}) : {};
  return (p.name || '') + ' ' + ((s && s.name) || '');
}

export function hatchOf(o, img) {
  if (typeof partHatch[o.key] !== 'number') {
    const node = nodeById[o.id];
    const src = img || (node && node.image ? node.image() : null);
    const h = src ? window.FomsPartPair.hatchFromImage(src) : null;
    if (typeof h === 'number') { partHatch[o.key] = h; }
  }
  return partHatch[o.key];
}

/** 주방 시트면 AI 이름표에 짝 규칙을 다시 적용한다(part-pair.js, 설계서 §3.1).
    사람이 고른 이름표는 넣지도 바꾸지도 않는다. 방금 분류한 그림(fresh)은 받은 그림으로 빗금을 센다.
    짝이 깨져 규칙이 붙였던 이름이 되돌아가면 알린다(사용성 평가 보통-2). AI 분류가 끝날 때마다 불리므로
    주방이 아닌 시트도 여기서 이름 딱지를 다시 그린다. */
export function applyKitchenPairs(fresh, img) {
  const pair = window.FomsPartPair, s = currentSheet();
  if (!pair || !s || !pair.isKitchen(sheetProductText(s))) { refreshPartBadges(); return; }
  // 기억을 따른 이름표('.m')는 사람이 고른 근거라 빗금 어림으로 바꾸지 않는다(설계서 2026-10-26-drawing-part-memory-spec §3.4)
  const pool = (s.objects || []).filter(function (o) { return o.type === 'image' && o.part && o.part.src === 'ai' && !isMemPart(o.part); });
  const items = pool.map(function (o) {
    return { id: o.id, ai: o.part.ai, conf: o.part.conf, label: o.part.label, hatch: hatchOf(o, o === fresh ? img : null) };
  });
  const th = partThreshold();
  const next = pair.pairLabels(items, th);
  const note = pair.releaseNote ? pair.releaseNote(items, next, th) : '';
  next.forEach(function (n) {
    const o = findObj(n.id);
    if (o && o.part && o.part.label !== n.label) {
      o.part = sanitizePart(partWith(o.part, { label: n.label, src: 'ai' }));
      markDirty();
      if (wiz.selected === o.id) { syncImageToolbar(o); }
    }
  });
  if (note) { toast(note); }
  refreshPartBadges();
}

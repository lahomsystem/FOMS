/** 사람이 고른 그림 종류를 기억에 남기고, 비슷한 그림이 따르게 한다. 주방 짝 규칙과 그림에서 재는 값도 여기 있다. */
import type { PartGuess } from '../part/ai';
import * as memory from '../part/memory';
import type { Lookalike } from '../part/memory';
import { hatchFromImage, isKitchen, pairLabels, releaseNote } from '../part/pair';
import { sizeOf, type Picture } from '../part/pixels';
import { fromImage } from '../part/textsize';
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
import type { ImageObject, Part, PartLabel, Sheet, SheetObject } from './types';

/** 저장할 수 있는 사람일 때만 기억을 켠다. */
export function initPartMemory(): void {
  if (!canSave) { return; }
  memory.init({
    base: API_BASE, orderId: ORDER_ID, fetch: jsonFetch, policy: CONFIG.part_memory || {},
    sheets: function () { return wiz.state.sheets || []; },
    imageFor: function (key) { const img = _annoImgCache[key]; return (img && img.complete && img.naturalWidth) ? img : null; }
  });
}

/** 사람이 고른 비슷한 그림이 있으면 그 종류를 따른다. 1.5초 안에 답이 없으면 AI 짐작 그대로다. */
export function memoryFollow(id: string, res: PartGuess | null): PartGuess | null | Promise<PartGuess | null> {
  const o = findObj(id) as ImageObject | null;
  if (!res || !o) { return res; }
  try {   // 기억이 어떻게 실패해도 AI 짐작으로 이어 간다. 종류 알아보기와 배치를 막지 않는다
    return memory.follow(o, res).then(function (v) {
      if (!v) { return res; }
      memory.noteSim(id, v.sim);
      return { ...res, label: v.label, head: memory.memHead(res.head) };
    }, function () { return res; });
  } catch (e) { return res; }
}

export function memoryLabelsChanged(): void { memory.labelsChanged(); }

/** 사람이 한 장을 고르면 이름표를 기억에 보내고, 같은 시트의 닮은 AI 이름표 그림을 같이 바꾼다. */
export function memoryAfterUserLabel(o: ImageObject, label: PartLabel): void {
  const s0 = currentSheet();
  if (!s0) { return; }
  memoryLabelsChanged();
  if (label === '미분류') { return; }
  memory.spread(s0, o, label).then(function (hits) {
    if (!hits.length || currentSheet() !== s0) { return; }   // 그 사이 시트를 옮겼으면 건드리지 않는다
    spreadLabel(hits, label);
  });
}

/** 닮은 그림의 이름표를 바꾼다. 되돌리기 한 번에 이것만 돌아간다. */
function spreadLabel(hits: Lookalike[], label: PartLabel): void {
  const simById: Record<string, number> = {}, changed: ImageObject[] = [];
  hits.forEach(function (h) {
    const x = findObj(h.id);
    simById[h.id] = h.sim;
    if (x && x.type === 'image' && x.part && x.part.src !== 'user' && x.part.label !== label) { changed.push(x); }
  });
  if (!changed.length) { return; }
  recordUndo();
  changed.forEach(function (x) {
    x.part = sanitizePart(partWith(x.part, { label: label, src: 'ai', head: memory.memHead(x.part!.head) }))!;
    memory.noteSim(x.id, simById[x.id]);
  });
  markDirty();
  refreshPartBadges();
  if (wiz.selected) { const so = findObj(wiz.selected); if (so && so.type === 'image') { syncImageToolbar(so); } }
  toast('비슷한 그림 ' + changed.length + '장도 같이 바꿨어요 — ' + label + ' · 되돌리기 Ctrl+Z', undefined);
  // 칸이 바뀌는 일이라, v2 가 사람이 고른 것처럼 고정을 풀고 다시 놓게 한다
  emitCore('labels', { ids: changed.map(function (x) { return x.id; }), by: 'user' });
  memoryLabelsChanged();
}

/** 점을 읽을 그림. 받은 그림이 없으면 그림판에 올라간 것을 쓰고, 아직 뜨지 않았으면 없다. */
function pictureOf(o: ImageObject, img: Picture | null | undefined): Picture | null | undefined {
  if (img) { return img; }
  const node = nodeById[o.id] as Konva.Image | undefined;
  return node && node.image ? node.image() as Picture | undefined : null;
}

/** 치수 글자의 높이(원본 픽셀). 처음 한 번만 재고 파일 key 로 기억한다. 못 재면 0 이다. */
export function partTextOf(o: ImageObject, img?: Picture | null): number {
  if (typeof partTextH[o.key] !== 'number') {
    const src = pictureOf(o, img);
    if (src && sizeOf(src).w) { partTextH[o.key] = fromImage(src); }
  }
  return partTextH[o.key] || 0;
}

/** 제품 이름과 시트 이름. 주방 도면인지 가리는 데 쓴다. */
export function sheetProductText(s: Sheet | null | undefined): string {
  const p = (s && isFiniteNum(s.product_index)) ? products[s.product_index] : undefined;
  return ((p && p.name) || '') + ' ' + ((s && s.name) || '');
}

/** 빗금 세기. 처음 한 번만 재고 파일 key 로 기억한다. 아직 재지 못했으면 없다. */
export function hatchOf(o: ImageObject, img?: Picture | null): number | undefined {
  if (typeof partHatch[o.key] !== 'number') {
    const src = pictureOf(o, img);
    const h = src ? hatchFromImage(src) : null;
    if (typeof h === 'number') { partHatch[o.key] = h; }
  }
  return partHatch[o.key];
}

/** 짝 규칙을 적용할 그림. 기억을 따른 이름표는 사람이 고른 것에서 온 것이라 빗금 어림으로 바꾸지 않는다. */
function isPairable(o: SheetObject): o is ImageObject & { part: Part } {
  return o.type === 'image' && !!o.part && o.part.src === 'ai' && !memory.isMem(o.part);
}

/** 주방 시트면 AI 이름표에 짝 규칙을 다시 적용한다. 사람이 고른 이름표는 넣지도 바꾸지도 않는다.
    방금 알아본 그림(`fresh`)은 받은 그림으로 빗금을 센다. 짝이 깨져 규칙이 붙였던 이름이 되돌아가면 알린다.
    종류를 알아볼 때마다 불리므로 주방이 아닌 시트도 여기서 이름 딱지를 다시 그린다. */
export function applyKitchenPairs(fresh: ImageObject, img: Picture): void {
  const s = currentSheet();
  if (!s || !isKitchen(sheetProductText(s))) { refreshPartBadges(); return; }
  const items = (s.objects || []).filter(isPairable).map(function (o) {
    return { id: o.id, ai: o.part.ai, conf: o.part.conf, label: o.part.label, hatch: hatchOf(o, o === fresh ? img : null) };
  });
  const th = partThreshold();
  const next = pairLabels(items, th);
  const note = releaseNote(items, next, th);
  next.forEach(function (n) {
    const o = findObj(n.id);
    if (o && o.type === 'image' && o.part && o.part.label !== n.label) {
      o.part = sanitizePart(partWith(o.part, { label: n.label, src: 'ai' }))!;
      markDirty();
      if (wiz.selected === o.id) { syncImageToolbar(o); }
    }
  });
  if (note) { toast(note, undefined); }
  refreshPartBadges();
}

/**
 * 틀 두 가지(위 띠형 · 왼쪽 기둥형)를 모두 셈해 그림이 크게 나오는 쪽을 고른다. 화면은 건드리지 않는다.
 * - 위 띠형: 위에 사진 · 자재와 특이 사항 · 상세 · 평면을 한 줄로 놓고 그 아래가 큰 그림 칸이다. 왼쪽 기둥형: 왼쪽에 사진 · 상세 · 평면을 쌓고,
 *   오른쪽 위에 자재 · 특이 사항, 그 아래에 큰 그림을 놓는다. 강조 문구는 늘 오른쪽 위다. 큰 그림이 없으면 상세와 평면이 그 자리를 쓴다.
 * - 띠 높이와 기둥 폭을 여러 값으로 재 본다. 점수 = 가장 작은 그림의 비율 + 큰 그림 비율의 절반 − 작은 치수 글자와 빈자리의 벌점.
 *   비율은 같은 그림을 예전 화면의 자동 배치로 놓았을 때(`base`)에 견주고, 그것을 모르면 원본에 견준다.
 * - 평면과 상세를 큰 그림 칸의 빈자리로 옮긴 틀도 재 본다(`fill.ts`). 주 그림을 키우는 일은 틀을 고른 뒤 `hero.ts` 가 한다.
 * - 장애물이 있으면 종이 칸 그대로와, 장애물을 뺀 빈 사각형에서도 틀을 재고 장애물에 닿는 틀은 버린다.
 */
import type { Box, Size } from '../core/types';
import type { Area } from '../part/pack';
import { penalty, place, subsets } from './fill';
import { choose } from './hero';
import { areas, corner, flow, GAP, HEAD, hits, room, row, rows, shelves, stack, type Laid, type Shelves } from './pack';
import type { Draft, Group, Inputs, Known, LayoutInput, LayoutOptions, Layouts, Move, NamedSize, Pic, PicSlot, Scored, SlotKey, Template, Unit } from './types';

export const AREA: Area = { x0: 53, y0: 53, x1: 1427, y1: 848 };
export const COLGAP = 18;
export const NOTE_PAD_X = 7;
export const NOTE_PAD_Y = 3;
export const STAMP_PAD = 10;
const NOTE_MIN_W = 300;
const UNSORTED_H = 170;
const UNSORTED_W = 200;
/** 칸 머리의 가장 좁은 폭. 이만큼 자리를 잡지 않으면 좁은 칸의 머리가 옆 칸 머리 위로 뻗는다. */
export const HEAD_MIN_W = 132;
export const MIN_TEXT = 8;
export const CROWD_PCT = 0.6; // 이보다 작은 그림이 있으면 시트를 나누라고 권한다

function sum(a: number[]): number { return a.reduce(function (s, v) { return s + v; }, 0); }

/** 자재표 열을 왼쪽부터 붙여 놓은 모습. */
function bomBlock(bom: NamedSize[]): Size & { cols: (NamedSize & { x: number })[] } {
  let x = 0;
  const cols = bom.map(function (b, i) { const c = { id: b.id, x: x + (i ? COLGAP : 0), w: b.w, h: b.h }; x = c.x + b.w; return c; });
  return { cols: cols, w: x, h: bom.length ? Math.max.apply(null, bom.map(function (b) { return b.h; })) : 0 };
}

function noteFlow(notes: NamedSize[], W: number): ReturnType<typeof flow> {
  return flow(notes.map(function (n) { return { id: n.id, w: n.w + 2 * NOTE_PAD_X, h: n.h + 2 * NOTE_PAD_Y }; }), W, 8);
}

function stampBox(s: NamedSize | null): NamedSize | null { return s ? { id: s.id, w: s.w + 2 * STAMP_PAD, h: s.h + 2 * STAMP_PAD } : null; }

function newRes(template: Template): Draft { return { template: template, moves: [], slots: [] }; }

function addPics(res: Draft, placed: Move[], ox: number, oy: number): void {
  placed.forEach(function (p) { res.moves.push({ id: p.id, x: Math.round(ox + p.x), y: Math.round(oy + p.y), w: p.w, h: p.h }); });
}

function addSlot(res: Draft, key: SlotKey, x: number, y: number, w: number, h: number): void {
  res.slots.push({ key: key, x: Math.round(x), y: Math.round(y), w: Math.round(w), h: Math.round(h) });
}

/** 머리가 있는 칸들을 (x, y)에 놓는다. */
function addShelves(res: Draft, sh: Shelves, x: number, y: number): void {
  addPics(res, sh.placed, x, y);
  sh.slots.forEach(function (s) { addSlot(res, s.key, x + s.x, y + s.y, s.w, s.h); });
}

/** 자재표 칸(머리 + 열)을 (x, y)에 놓는다. */
function putBom(res: Draft, inp: Inputs, x: number, y: number): Size {
  const b = bomBlock(inp.bom);
  if (!inp.bom.length) { return { w: 0, h: 0 }; }
  addSlot(res, 'bom', x, y, b.w, HEAD + b.h);
  b.cols.forEach(function (c) { res.moves.push({ id: c.id, x: Math.round(x + c.x), y: Math.round(y + HEAD), w: c.w, h: c.h }); });
  return { w: b.w, h: HEAD + b.h };
}

/** 특이 사항(머리 + 딱지 흐름)을 (x, y)에 놓는다. */
function putNotes(res: Draft, inp: Inputs, x: number, y: number, W: number): Size {
  if (!inp.notes.length) { return { w: 0, h: 0 }; }
  const f = noteFlow(inp.notes, W);
  addSlot(res, 'notes', x, y, W, HEAD + f.h);
  f.placed.forEach(function (p) {
    res.moves.push({ id: p.id, x: Math.round(x + p.x + NOTE_PAD_X), y: Math.round(y + HEAD + p.y + NOTE_PAD_Y), w: p.w - 2 * NOTE_PAD_X, h: p.h - 2 * NOTE_PAD_Y });
  });
  return { w: W, h: HEAD + f.h };
}

function putStamp(res: Draft, st: NamedSize, x: number, y: number): void {
  addSlot(res, 'stamp', x, y, st.w, st.h);
  res.moves.push({ id: st.id, x: Math.round(x + STAMP_PAD), y: Math.round(y + STAMP_PAD), w: st.w - 2 * STAMP_PAD, h: st.h - 2 * STAMP_PAD });
}

/** 큰 그림 칸에 놓을 묶음과, 띠 · 기둥에 남는 작은 칸. */
interface Big { groups: Group[]; smallKeys: PicSlot[] }

function single(list: Pic[]): Unit[] { return list.map(function (it) { return { members: [it] }; }); }

/** 큰 그림 칸 묶음 — 큰 그림이 있으면 [정면(main) · 입체(iso)], 없으면 [상세 · 평면]. */
function bigGroups(inp: Inputs): Big {
  const g: Group[] = [], hasUnits = inp.units.length > 0;
  if (hasUnits) {
    (['main', 'iso'] as const).forEach(function (k) {
      const u = inp.units.filter(function (x) { return x.slot === k; });
      if (u.length) { g.push({ key: k, units: u }); }
    });
  } else {
    if (inp.detail.length) { g.push({ key: 'detail', units: single(inp.detail) }); }
    if (inp.plan.length) { g.push({ key: 'plan', units: single(inp.plan) }); }
  }
  return { groups: g, smallKeys: hasUnits ? ['detail', 'plan'] : [] };
}

/** 종류를 모르는 그림을 (x, y)에 두었을 때의 큰 그림 칸. */
interface Beside { big: Shelves; w: number; h: number; rest: Laid; x: number; y: number }

/** 종류를 모르는 그림을 둘 곳 — 맨 아래 낮은 줄과 오른쪽 좁은 기둥 가운데 큰 그림이 크게 나오는 쪽. */
function besideBig(unsorted: Pic[], lay: (w: number, h: number) => Shelves | null, { x, y, w, h }: Box, same: boolean): Beside | null {
  const below = row(unsorted, w, UNSORTED_H - HEAD, same), side = stack(unsorted, UNSORTED_W, h - HEAD, same);
  let a: Beside | null = null, b: Beside | null = null;
  if (below) {
    const high = h - (HEAD + below.h + GAP), big = lay(w, high);
    a = big && { big: big, w: w, h: high, rest: below, x: x, y: y + h - (HEAD + below.h) };
  }
  if (side) {
    const sideW = Math.max(side.w, HEAD_MIN_W);   // 좁은 기둥도 머리 폭만큼 잡는다. 머리가 칸 밖으로 뻗지 않게
    const wide = w - sideW - GAP, big = lay(wide, h);
    b = big && { big: big, w: wide, h: h, rest: side, x: x + w - sideW, y: y };
  }
  return b && (!a || b.big.t > a.big.t * 1.001) ? b : a;
}

/**
 * 큰 그림과 종류를 모르는 그림을 칸에 놓는다. 종류를 모르는 그림은 큰 그림과 배율을 나누지 않고 따로 둔다. 같이 두면 사람이 종류를
 * 고르기 전까지 큰 그림이 반으로 작아진다.
 */
function putBig(res: Draft, inp: Inputs, groups: Group[], at: Box, same: boolean): boolean {
  const none: Shelves = { placed: [], slots: [], w: 0, h: 0, t: Infinity }, { x, y } = at;
  function lay(w: number, h: number): Shelves | null { return groups.length ? shelves(groups, w, h, same) : none; }
  const mixed = inp.unsorted.length ? besideBig(inp.unsorted, lay, at, same) : null;
  const big = inp.unsorted.length ? mixed?.big : lay(at.w, at.h);
  if (!big) { return false; }
  if (groups.length) { res.big = { x: x, y: y, w: mixed ? mixed.w : at.w, h: mixed ? mixed.h : at.h }; }
  addShelves(res, big, x, y);
  if (mixed) {
    addSlot(res, 'unsorted', mixed.x, mixed.y, mixed.rest.w, HEAD + mixed.rest.h);
    addPics(res, mixed.rest.placed, mixed.x, mixed.y + HEAD);
  }
  return true;
}

/** 띠 · 기둥에 남는 칸인가 — 그림이 있고 큰 그림 칸 빈자리로 옮기지 않은 칸. */
function inBand(inp: Inputs, moved: PicSlot[]): (key: PicSlot) => boolean {
  return function (k) { return picsOf(inp, k).length > 0 && moved.indexOf(k) < 0; };
}

/** 그 칸의 그림들. 큰 그림은 묶음으로 다니므로 여기에 없다. */
export function picsOf(inp: Pick<LayoutInput, 'photo' | 'detail' | 'plan' | 'unsorted'>, key: PicSlot): Pic[] {
  return key === 'main' || key === 'iso' ? [] : inp[key];
}

/** 위 띠에서 자재와 특이 사항이 차지하는 크기. 폭은 칸 머리와 특이 사항이 들어갈 만큼은 잡는다. */
function textColumn(inp: Inputs): Size {
  const bom = bomBlock(inp.bom), hasBom = inp.bom.length > 0, hasNotes = inp.notes.length > 0;
  const bare = hasNotes ? NOTE_MIN_W + 40 : 0;
  const w = hasBom ? Math.max(bom.w, HEAD_MIN_W, hasNotes ? NOTE_MIN_W : 0) : bare;
  const nH = hasNotes ? HEAD + noteFlow(inp.notes, w).h : 0;
  return { w: w, h: (hasBom ? HEAD + bom.h : 0) + (hasNotes ? (hasBom ? GAP : 0) + nH : 0) };
}

/** 높이 h 로 줄인 띠 칸. */
type Cell = (key: PicSlot, h: number) => Laid | null;

/** 띠의 작은 칸들이 폭 avail 에 모두 들어가게 줄이는 비율. 너무 작아지면 0. */
function shrink(keys: PicSlot[], cell: Cell, height: number, avail: number): number {
  function widths(k: number): number[] {
    return keys.map(function (key) { const r = cell(key, height * k); return r ? Math.max(r.w, HEAD_MIN_W) : Infinity; });
  }
  if (!keys.length || !(sum(widths(1)) > avail)) { return 1; }
  let lo = 0, hi = 1;
  for (let i = 0; i < 24; i++) { const mid = (lo + hi) / 2; if (sum(widths(mid)) <= avail) { lo = mid; } else { hi = mid; } }
  return lo > 0.05 ? lo : 0;
}

/** 큰 그림과 옮길 칸까지 놓아 틀을 마친다. `free` 는 옮길 칸의 자리를 찾을 곳이고, 없으면 큰 그림 칸이다. */
function finish(res: Draft, inp: Inputs, big: Big, at: Box, moved: PicSlot[], free: Box | null, same: boolean): Draft | null {
  const spot = room(at.x, at.y, at.w, at.h, inp.obstacles, big.groups, same);
  return putBig(res, inp, big.groups, spot, same) && place(res, inp, moved, free || spot, same, big.groups) ? res : null;
}

/** 위 띠의 칸을 차례대로 놓는다. 다음 칸이 놓일 x 를 준다. */
function putBand(res: Draft, inp: Inputs, order: (PicSlot | 'text')[], cell: (key: PicSlot) => Laid | null, textW: number): number {
  const { x0, y0 } = inp.area;
  let x = x0;
  order.forEach(function (key) {
    if (key === 'text') {
      const b = putBom(res, inp, x, y0);
      putNotes(res, inp, x, y0 + (b.h ? b.h + GAP : 0), textW);
      x += textW + GAP;
      return;
    }
    const r = cell(key);
    if (!r) { return; }
    addSlot(res, key, x, y0, r.w, HEAD + r.h);
    addPics(res, r.placed, x, y0 + HEAD);
    x += Math.max(r.w, HEAD_MIN_W) + GAP;
  });
  return x;
}

/** 위 띠에 놓을 것과 띠 높이. */
interface Strip { height: number; text: Size; st: NamedSize | null; smalls: PicSlot[]; fold: boolean }

/** 띠 칸(자재 · 상세 · 평면 · 사진)과 강조 문구를 놓는다. 들어가지 않으면 false. */
function putStrip(res: Draft, inp: Inputs, o: LayoutOptions, { height, text, st, smalls, fold }: Strip, same: boolean): boolean {
  const A = inp.area, cw = corner(inp, A), stampW = st ? st.w + GAP : 0;
  const cell: Cell = function (key, h) {
    return fold && key === 'detail' ? stack(rows(inp.detail, 2, same), Infinity, h, same) : row(picsOf(inp, key), Infinity, h, same);
  };
  const avail = A.x1 - A.x0 - cw - (text.w ? text.w + GAP : 0) - stampW - GAP * Math.max(0, smalls.length - 1);
  const cH = height - HEAD, k = shrink(smalls, cell, cH, avail);
  if (!k) { return false; }
  const column = text.w ? ['text' as const] : [], pics = smalls.filter(function (key) { return key !== 'photo'; });
  const photo = smalls.filter(function (key) { return key === 'photo'; });
  const order = o.photoFirst === false ? [...column, ...pics, ...photo] : [...photo, ...column, ...pics];
  const x = putBand(res, inp, order, function (key) { return cell(key, cH * k); }, text.w);
  if (!st) { return true; }
  if (cw && x - GAP > A.x1 - cw - st.w) { return false; }   // 발주 리스트 칸 앞 강조가 띠와 겹치면 못 놓는다
  putStamp(res, st, A.x1 - cw - st.w, A.y0);
  return true;
}

/** 위 띠형. fold 면 상세를 두 줄로 접고, moved 의 칸은 띠에서 빼 빈자리에 놓는다. */
function band(inp: Inputs, o: LayoutOptions, height: number, fold = false, moved: PicSlot[] = []): Draft | null {
  const A = inp.area, W = A.x1 - A.x0, same = o.sameScale !== false, big = bigGroups(inp);
  const res = newRes('band'), text = textColumn(inp), st = stampBox(inp.stamp);
  const smalls = big.smallKeys.concat(['photo']).filter(inBand(inp, moved)), anyBand = text.w > 0 || smalls.length > 0;
  const Hb = anyBand ? height : 0;
  if (anyBand && (Math.max(text.h, st ? st.h : 0) > Hb || Hb - HEAD < 40)) { return null; }
  if (!putStrip(res, inp, o, { height: Hb, text: text, st: st, smalls: smalls, fold: fold }, same)) { return null; }
  const y = A.y0 + (anyBand ? Hb + GAP : 0), whole = { x: A.x0, y: A.y0, w: W, h: A.y1 - A.y0 };
  return finish(res, inp, big, { x: A.x0, y: y, w: W, h: A.y1 - y }, moved, whole, same);
}

/** 왼쪽 기둥 — 사진은 기둥 폭 · 높이 40% 안에, 나머지(상세 · 평면)는 남은 높이에 한 배율로. 들어가지 않으면 false. */
function putPillar(res: Draft, inp: Inputs, keys: PicSlot[], W: number, same: boolean): boolean {
  const A = inp.area, H = A.y1 - A.y0, rest = keys.filter(function (k) { return k !== 'photo'; });
  let y = A.y0, ph: Laid | null = null;
  if (rest.length < keys.length) {
    ph = stack(inp.photo, W, (rest.length ? 0.4 * H : H) - HEAD, same);
    if (!ph) { return false; }
  }
  const sh = shelves(rest.map(function (k) { return { key: k, units: single(picsOf(inp, k)) }; }), W, H - (ph ? ph.h + HEAD + GAP : 0), same);
  if (!sh) { return false; }
  function putPhoto(photo: Laid | null): void {
    if (!photo) { return; }
    addSlot(res, 'photo', A.x0, y, photo.w, HEAD + photo.h);
    addPics(res, photo.placed, A.x0, y + HEAD);
    y += HEAD + photo.h + GAP;
  }
  const isPhotoFirst = keys[0] === 'photo';
  putPhoto(isPhotoFirst ? ph : null);
  addShelves(res, sh, A.x0, y);
  y += sh.h + (sh.h ? GAP : 0);
  putPhoto(isPhotoFirst ? null : ph);
  return true;
}

/** 오른쪽 위에 자재 · 특이 사항 · 강조 문구를 놓고 쓴 높이를 준다. 강조가 자재와 겹치면 null. */
function putCorner(res: Draft, inp: Inputs, rx: number): number | null {
  const A = inp.area, W = A.x1 - rx, cw = corner(inp, A), st = stampBox(inp.stamp), b = putBom(res, inp, rx, A.y0);
  const bw = b.w ? Math.max(b.w, HEAD_MIN_W) + GAP : 0, under = b.h ? b.h + GAP : 0;   // 특이 사항은 자재 머리 폭 뒤에서 — 머리끼리 겹치지 않게
  const notesW = W - cw - bw - (st ? st.w + GAP : 0);
  let nh = 0;
  if (inp.notes.length) {
    nh = notesW >= NOTE_MIN_W ? putNotes(res, inp, rx + bw, A.y0, notesW).h
      : putNotes(res, inp, rx, A.y0 + under, Math.max(b.w, NOTE_MIN_W)).h + under;
  }
  if (!st) { return Math.max(b.h, nh); }
  if (cw && bw + st.w > W - cw) { return null; }
  putStamp(res, st, A.x1 - cw - st.w, A.y0);
  return Math.max(b.h, nh, st.h);
}

/** 왼쪽 기둥형 — 기둥 폭 Wc. moved 의 칸은 기둥에서 빼 빈자리에 놓는다. */
function column(inp: Inputs, o: LayoutOptions, Wc: number, moved: PicSlot[] = []): Draft | null {
  const A = inp.area, res = newRes('column'), same = o.sameScale !== false, big = bigGroups(inp), photo: PicSlot[] = ['photo'];
  const keys = (o.photoFirst === false ? big.smallKeys.concat(photo) : photo.concat(big.smallKeys)).filter(inBand(inp, moved));
  if (!keys.length || !putPillar(res, inp, keys, Wc, same)) { return null; }   // 기둥에 넣을 것이 없으면 위 띠형과 같다
  const rx = A.x0 + Wc + GAP, topH = putCorner(res, inp, rx);
  if (topH === null) { return null; }
  const by = A.y0 + (topH ? topH + GAP : 0), at = { x: rx, y: by, w: A.x1 - rx, h: A.y1 - by };
  return finish(res, inp, big, at, moved, corner(inp, A) ? at : null, same);
}

/** 틀에서 잰 가장 작은 것들. 없으면 Infinity 다. */
interface Least { pct: Record<string, number>; minPct: number; minId: string | null; mainPct: number; minText: number }

/** 기준에 견준 크기. 기준은 있는데 이 그림의 것만 없으면 null. */
function pctOf(m: Move, it: Known, base: Size | undefined, hasBase: boolean): number | null {
  if (!hasBase) { return m.h / it.nh; }
  return base && base.h > 0 ? m.h / base.h : null;
}

/** 큰 그림 비율을 재는 그림인가. 주 그림을 키운 틀에서는 주 그림만 잰다. */
function isMain(res: Draft, it: Known, id: string): boolean {
  return (it.slot === 'main' || it.slot === 'iso') && (!res.hero || res.hero.indexOf(id) >= 0);
}

function least(res: Draft, inp: Inputs, hasBase: boolean): Least {
  const low: Least = { pct: {}, minPct: Infinity, minId: null, mainPct: Infinity, minText: Infinity };
  res.moves.forEach(function (m) {
    const it = inp.byId[m.id];
    if (!it || !(it.nh > 0)) { return; }
    const p = pctOf(m, it, inp.base[m.id], hasBase);
    if (p !== null) { low.pct[m.id] = p; }
    if (it.slot === 'photo' || it.slot === 'unsorted') { return; }   // 사진 · 종류를 고르기 전 그림은 '가장 작은 그림'에서 뺀다
    if (p !== null) {
      if (p < low.minPct) { low.minPct = p; low.minId = m.id; }
      if (isMain(res, it, m.id)) { low.mainPct = Math.min(low.mainPct, p); }
    }
    if (it.tx > 0) { low.minText = Math.min(low.minText, it.tx * m.h / it.nh); }
  });
  return low;
}

function known(v: number): number | null { return v === Infinity ? null : v; }

/** 틀에 점수를 매긴다. 받은 틀에 바로 적는다. */
function score(res: Draft, inp: Inputs, o: LayoutOptions): Scored {
  const hasBase = Object.keys(inp.base).length > 0, { pct, minPct, minId, mainPct, minText } = least(res, inp, hasBase);
  const lim = o.minText && o.minText > 0 ? o.minText : MIN_TEXT, mp = known(minPct) ?? 1;
  const points = mp + 0.5 * (known(mainPct) ?? mp) - (minText < lim ? 2 + (lim - minText) : 0);
  const blank = o.raw ? 0 : penalty(res, inp);   // 주 그림을 키우며 다시 놓을 틀은 빈자리를 보지 않는다
  return Object.assign(res, {
    pct: pct, pctBase: hasBase ? 'v1' as const : 'natural' as const, minPct: known(minPct), minId: minId, mainPct: known(mainPct),
    minText: known(Math.round(minText * 10) / 10), score: points - blank,
    crowded: (hasBase && minPct < CROWD_PCT) || minText < lim,
  });
}

/** 점수가 가장 높은 틀. 점수가 같으면 tie 가 큰 쪽이고, tie 가 없으면 먼저 잰 쪽이다. */
function best(list: (Draft | null)[], inp: Inputs, o: LayoutOptions, tie?: (res: Draft) => number): Scored | null {
  let top: Scored | null = null;
  for (const draft of list) {
    if (!draft) { continue; }
    const r = score(draft, inp, o);
    if (!top || r.score > top.score + 1e-9 || (tie && r.score > top.score - 1e-9 && tie(r) > tie(top) + 1)) { top = r; }
  }
  return top;
}

function inputsOf(input: LayoutInput): Inputs {
  const byId: Inputs['byId'] = {};
  function mark(list: Pic[], slot: PicSlot): void { list.forEach(function (it) { byId[it.id] = { nw: it.nw, nh: it.nh, tx: it.tx, slot: slot }; }); }
  (['photo', 'detail', 'plan', 'unsorted'] as const).forEach(function (k) { mark(input[k], k); });
  input.units.forEach(function (u) { mark(u.members, u.slot); });
  return { ...input, area: AREA, full: AREA, byId: byId };
}

/** 재 본 틀. 장애물에 닿는 것은 null 이다. */
interface Tried {
  /** 띠 높이와 기둥 폭만 바꾼 것. */
  bands: (Draft | null)[];
  cols: (Draft | null)[];
  /** 띠의 상세를 두 줄로 접은 것까지. 머리만 있는 띠는 넣지 않는다. */
  folds: (Draft | null)[];
  /** 평면과 상세를 빈자리로 옮긴 것. */
  movedBands: (Draft | null)[];
  movedCols: (Draft | null)[];
}

/** 지금 칸(`inp.area`)에서 띠 높이와 기둥 폭을 바꿔 가며 틀을 만든다. */
function tryArea(inp: Inputs, o: LayoutOptions, movings: PicSlot[][], tried: Tried): void {
  const top = 0.55 * (inp.area.y1 - inp.area.y0), wide = 0.45 * (inp.area.x1 - inp.area.x0), fold = inp.detail.length > 1;
  function clear(r: Draft | null): Draft | null { return r && hits(r, inp.obstacles) ? null : r; }
  for (let v = 64; v <= top; v += 8) {
    const one = clear(band(inp, o, v));
    tried.bands.push(one);
    tried.folds.push(one);
    if (fold) { tried.folds.push(clear(band(inp, o, v, true))); }
  }
  tried.bands.push(clear(band(inp, o, 0)));
  for (let v = 160; v <= wide; v += 12) { tried.cols.push(clear(column(inp, o, v))); }
  movings.forEach(function (moved) {   // 틀 수가 몇 배로 늘어 눈금은 두 배 성기게 잰다
    for (let v = 64; v <= top; v += 16) {
      tried.movedBands.push(clear(band(inp, o, v, false, moved)));
      if (fold && moved.indexOf('detail') < 0) { tried.movedBands.push(clear(band(inp, o, v, true, moved))); }
    }
    for (let v = 160; v <= wide; v += 24) { tried.movedCols.push(clear(column(inp, o, v, moved))); }
  });
}

function tryAll(inp: Inputs, o: LayoutOptions): Tried {
  const tried: Tried = { bands: [], cols: [], folds: [], movedBands: [], movedCols: [] };
  const small = (['detail', 'plan'] as const).filter(function (k) { return inp[k].length; });
  const movings = inp.units.length ? subsets(small).slice(1) : [];
  areas(inp.full, inp.obstacles).forEach(function (area) {
    inp.area = area;
    tryArea(inp, o, movings, tried);
  });
  inp.area = inp.full;
  return tried;
}

/** 추천할 틀. 둘 다 놓이면 빈자리까지 본 점수(`scores`)로 고른다. */
function recommended(out: Record<Template, Scored | null>, plain: Record<Template, Scored | null>, scores: Record<Template, number>): Template | '' {
  if (plain.band && plain.column) { return scores.column > scores.band + 0.005 ? 'column' : 'band'; }
  if (out.band) { return 'band'; }
  return out.column ? 'column' : '';
}

/** 띠형과 기둥형을 모두 재 보고, 놓을 틀과 추천할 틀을 준다. */
export function compute(input: LayoutInput, o: LayoutOptions): Layouts {
  const inp = inputsOf(input), tried = tryAll(inp, o);
  const cands = { band: tried.folds.concat(tried.movedBands), column: tried.cols.concat(tried.movedCols) };
  const kit = { groups: bigGroups(inp).groups, score: function (r: Draft): Scored { return score(r, inp, o); }, cands: cands };
  function fill(r: Draft): number { return r.moves.reduce(function (a, m) { return a + (inp.byId[m.id] ? m.w * m.h : 0); }, 0); }
  // 주 그림을 키울 틀은 빈자리를 빼지 않은 점수로, 고르게 놓을 틀은 뺀 점수로 고른다. 같은 틀에 두 번 매기므로 이 차례를 지킨다.
  const raw = { ...o, raw: true }, plain = { band: best(tried.bands, inp, raw), column: best(tried.cols, inp, raw) };
  const even = { band: best(cands.band, inp, o, fill), column: best(cands.column, inp, o, fill) };
  const scores = { band: even.band ? even.band.score : 0, column: even.column ? even.column.score : 0 };   // 키우면 점수가 바뀌니 먼저 적어 둔다
  const out: Record<Template, Scored | null> = {
    band: choose(plain.band, even.band, inp, o, kit), column: choose(plain.column, even.column, inp, o, kit),
  };
  const rec = recommended(out, plain, scores), pref = o.prefer || '';
  return { ...out, rec: rec, best: pref && out[pref] ? pref : rec };
}

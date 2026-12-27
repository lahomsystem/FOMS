/** 위 띠형과 왼쪽 기둥형. 띠 높이나 기둥 폭 하나를 받아 틀을 만든다. 들어가지 않으면 null 이다. */
import type { Box, Size } from '../core/types';
import { place } from './fill';
import { addPics, addShelves, addSlot, bigGroups, bomBlock, HEAD_MIN_W, newRes, NOTE_MIN_W, noteFlow, picsOf, putBig, putBom, putNotes, putStamp, single,
  stampBox, type Big } from './layout-base';
import { corner, GAP, HEAD, room, row, rows, shelves, stack, type Laid } from './pack';
import type { Draft, Inputs, LayoutOptions, NamedSize, PicSlot } from './types';

function sum(a: number[]): number { return a.reduce(function (s, v) { return s + v; }, 0); }

/** 띠 · 기둥에 남는 칸인가 — 그림이 있고 큰 그림 칸 빈자리로 옮기지 않은 칸. */
function inBand(inp: Inputs, moved: PicSlot[]): (key: PicSlot) => boolean {
  return function (k) { return picsOf(inp, k).length > 0 && moved.indexOf(k) < 0; };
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
export function band(inp: Inputs, o: LayoutOptions, height: number, fold = false, moved: PicSlot[] = []): Draft | null {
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
export function column(inp: Inputs, o: LayoutOptions, Wc: number, moved: PicSlot[] = []): Draft | null {
  const A = inp.area, res = newRes('column'), same = o.sameScale !== false, big = bigGroups(inp), photo: PicSlot[] = ['photo'];
  const keys = (o.photoFirst === false ? big.smallKeys.concat(photo) : photo.concat(big.smallKeys)).filter(inBand(inp, moved));
  if (!keys.length || !putPillar(res, inp, keys, Wc, same)) { return null; }   // 기둥에 넣을 것이 없으면 위 띠형과 같다
  const rx = A.x0 + Wc + GAP, topH = putCorner(res, inp, rx);
  if (topH === null) { return null; }
  const by = A.y0 + (topH ? topH + GAP : 0), at = { x: rx, y: by, w: A.x1 - rx, h: A.y1 - by };
  return finish(res, inp, big, at, moved, corner(inp, A) ? at : null, same);
}

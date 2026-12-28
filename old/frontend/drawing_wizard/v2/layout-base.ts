/** 두 틀이 함께 쓰는 치수와, 글자 칸 · 큰 그림 칸을 놓는 셈. */
import type { Box, Size } from '../core/types';
import type { Area } from '../part/pack';
import { flow, GAP, HEAD, row, shelves, stack, type Laid, type Shelves } from './pack';
import type { Draft, Group, Inputs, LayoutInput, Move, NamedSize, Pic, PicSlot, SlotKey, Template, Unit } from './types';

export const AREA: Area = { x0: 53, y0: 53, x1: 1427, y1: 848 };
export const COLGAP = 18;
export const NOTE_PAD_X = 7;
export const NOTE_PAD_Y = 3;
export const STAMP_PAD = 10;
export const NOTE_MIN_W = 300;
const UNSORTED_H = 170;
const UNSORTED_W = 200;
/** 칸 머리의 가장 좁은 폭. 이만큼 자리를 잡지 않으면 좁은 칸의 머리가 옆 칸 머리 위로 뻗는다. */
export const HEAD_MIN_W = 132;
export const MIN_TEXT = 8;
export const CROWD_PCT = 0.6; // 이보다 작은 그림이 있으면 시트를 나누라고 권한다

/** 자재표 열을 왼쪽부터 붙여 놓은 모습. */
export function bomBlock(bom: NamedSize[]): Size & { cols: (NamedSize & { x: number })[] } {
  let x = 0;
  const cols = bom.map(function (b, i) { const c = { id: b.id, x: x + (i ? COLGAP : 0), w: b.w, h: b.h }; x = c.x + b.w; return c; });
  return { cols: cols, w: x, h: bom.length ? Math.max.apply(null, bom.map(function (b) { return b.h; })) : 0 };
}

export function noteFlow(notes: NamedSize[], W: number): ReturnType<typeof flow> {
  return flow(notes.map(function (n) { return { id: n.id, w: n.w + 2 * NOTE_PAD_X, h: n.h + 2 * NOTE_PAD_Y }; }), W, 8);
}

export function stampBox(s: NamedSize | null): NamedSize | null { return s ? { id: s.id, w: s.w + 2 * STAMP_PAD, h: s.h + 2 * STAMP_PAD } : null; }

export function newRes(template: Template): Draft { return { template: template, moves: [], slots: [] }; }

export function addPics(res: Draft, placed: Move[], ox: number, oy: number): void {
  placed.forEach(function (p) { res.moves.push({ id: p.id, x: Math.round(ox + p.x), y: Math.round(oy + p.y), w: p.w, h: p.h }); });
}

export function addSlot(res: Draft, key: SlotKey, x: number, y: number, w: number, h: number): void {
  res.slots.push({ key: key, x: Math.round(x), y: Math.round(y), w: Math.round(w), h: Math.round(h) });
}

/** 머리가 있는 칸들을 (x, y)에 놓는다. */
export function addShelves(res: Draft, sh: Shelves, x: number, y: number): void {
  addPics(res, sh.placed, x, y);
  sh.slots.forEach(function (s) { addSlot(res, s.key, x + s.x, y + s.y, s.w, s.h); });
}

/** 자재표 칸(머리 + 열)을 (x, y)에 놓는다. */
export function putBom(res: Draft, inp: Inputs, x: number, y: number): Size {
  const b = bomBlock(inp.bom);
  if (!inp.bom.length) { return { w: 0, h: 0 }; }
  addSlot(res, 'bom', x, y, b.w, HEAD + b.h);
  b.cols.forEach(function (c) { res.moves.push({ id: c.id, x: Math.round(x + c.x), y: Math.round(y + HEAD), w: c.w, h: c.h }); });
  return { w: b.w, h: HEAD + b.h };
}

/** 특이 사항(머리 + 딱지 흐름)을 (x, y)에 놓는다. */
export function putNotes(res: Draft, inp: Inputs, x: number, y: number, W: number): Size {
  if (!inp.notes.length) { return { w: 0, h: 0 }; }
  const f = noteFlow(inp.notes, W);
  addSlot(res, 'notes', x, y, W, HEAD + f.h);
  f.placed.forEach(function (p) {
    res.moves.push({ id: p.id, x: Math.round(x + p.x + NOTE_PAD_X), y: Math.round(y + HEAD + p.y + NOTE_PAD_Y), w: p.w - 2 * NOTE_PAD_X, h: p.h - 2 * NOTE_PAD_Y });
  });
  return { w: W, h: HEAD + f.h };
}

export function putStamp(res: Draft, st: NamedSize, x: number, y: number): void {
  addSlot(res, 'stamp', x, y, st.w, st.h);
  res.moves.push({ id: st.id, x: Math.round(x + STAMP_PAD), y: Math.round(y + STAMP_PAD), w: st.w - 2 * STAMP_PAD, h: st.h - 2 * STAMP_PAD });
}

/** 큰 그림 칸에 놓을 묶음과, 띠 · 기둥에 남는 작은 칸. */
export interface Big { groups: Group[]; smallKeys: PicSlot[] }

export function single(list: Pic[]): Unit[] { return list.map(function (it) { return { members: [it] }; }); }

/** 큰 그림 칸 묶음 — 큰 그림이 있으면 [정면(main) · 입체(iso)], 없으면 [상세 · 평면]. */
export function bigGroups(inp: Inputs): Big {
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
export function putBig(res: Draft, inp: Inputs, groups: Group[], at: Box, same: boolean): boolean {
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

/** 그 칸의 그림들. 큰 그림은 묶음으로 다니므로 여기에 없다. */
export function picsOf(inp: Pick<LayoutInput, 'photo' | 'detail' | 'plan' | 'unsorted'>, key: PicSlot): Pic[] {
  return key === 'main' || key === 'iso' ? [] : inp[key];
}

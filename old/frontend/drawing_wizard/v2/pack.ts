/**
 * 칸 안에 그림과 글자를 늘어놓는 셈. 화면은 건드리지 않고, 답은 칸의 왼쪽 위(0, 0)에서 잰 자리다.
 * `same` 이면 한 칸의 그림을 모두 같은 배율로 놓아 폭 1000 모듈과 500 모듈이 두 배로 보인다. 아니면 높이를 맞춘다.
 * 어느 쪽이든 원본의 1.25배까지만 키운다. 짝은 한 묶음으로 옆에 붙인다.
 */
import type { Box } from '../core/types';
import { freeRects, type Area } from '../part/pack';
import type { Draft, Group, Inputs, Move, NamedSize, Obstacle, Pic, SlotBox, Unit } from './types';

export const GAP = 16;
export const HEAD = 24;
export const MAX_UP = 1.25;
const ITER = 32;

/** 크기를 정한 묶음. `ws` · `hs` 는 그림마다의 폭과 높이, `sc` 는 배율이다. */
export interface Block { ws: number[]; hs: number[]; sc: number; w: number; h: number }

export interface PlacedPic extends Move { sc: number }

/** 놓은 결과. `t` 는 배율이거나(`same`) 묶음 높이다. */
export interface Laid { placed: PlacedPic[]; w: number; h: number; t: number }

/** 여러 칸을 놓은 결과. */
export interface Shelves extends Laid { slots: SlotBox[]; over?: boolean }

export function unitH(u: Unit): number { return Math.max.apply(null, u.members.map(function (m) { return m.nh; })); }

/** 묶음 하나를 값 t 로 놓을 크기. same 이면 t = 배율, 아니면 t = 묶음 높이(px). */
export function block(u: Unit, t: number, same: boolean): Block {
  const sc = same ? t : t / unitH(u);
  const ws = u.members.map(function (m) { return Math.max(1, Math.round(m.nw * sc)); });
  const hs = u.members.map(function (m) { return Math.max(1, Math.round(m.nh * sc)); });
  return { ws: ws, hs: hs, sc: sc, w: ws.reduce(function (a, b) { return a + b; }, 0) + GAP * (ws.length - 1),
    h: Math.max.apply(null, hs) };
}

/** t 의 위 한계 — 원본의 MAX_UP 배까지. */
export function tCap(units: Unit[], same: boolean): number {
  if (same) { return MAX_UP; }
  return MAX_UP * Math.min.apply(null, units.map(unitH));
}

function asUnits(items: (Pic | Unit)[]): Unit[] { return items.map(function (it) { return 'members' in it ? it : { members: [it] }; }); }

/** 가장 큰 t 를 이분 탐색 — fits(t) 가 참인 가장 큰 값(0 이면 못 놓음). */
export function search(hi: number, fits: (t: number) => boolean): number {
  if (!(hi > 0)) { return 0; }
  if (fits(hi)) { return hi; }
  let lo = 0;
  for (let i = 0; i < ITER; i++) {
    const mid = (lo + hi) / 2;
    if (fits(mid)) { lo = mid; } else { hi = mid; }
  }
  return lo;
}

/** 묶음 안의 그림을 x 부터 나란히, 바닥을 맞춰 놓는다. y 는 묶음의 윗변이다. */
function unitPics(u: Unit, bl: Block, x: number, y: number): PlacedPic[] {
  let mx = x;
  return u.members.map(function (m, k) {
    const w = bl.ws[k]!, h = bl.hs[k]!, one = { id: m.id, x: mx, y: y + bl.h - h, w: w, h: h, sc: bl.sc };
    mx += w + GAP;
    return one;
  });
}

function placeRow(units: Unit[], t: number, same: boolean, y0: number): Omit<Laid, 't'> {
  let x = 0, h = 0;
  const out: PlacedPic[] = [];
  units.forEach(function (u, i) {
    const bl = block(u, t, same);
    if (i) { x += GAP; }
    out.push(...unitPics(u, bl, x, y0));
    x += bl.w;
    h = Math.max(h, bl.h);
  });
  return { placed: out, w: x, h: h };
}

/** 한 줄에 가로로 — 폭 maxW · 높이 maxH 안에서 가장 크게. */
export function row(items: (Pic | Unit)[], maxW: number, maxH: number, same: boolean): Laid | null {
  const units = asUnits(items);
  if (!units.length) { return { placed: [], w: 0, h: 0, t: 0 }; }
  const t = search(tCap(units, same), function (v) {
    const r = placeRow(units, v, same, 0);
    return r.w <= maxW && r.h <= maxH;
  });
  return t > 0 ? { ...placeRow(units, t, same, 0), t: t } : null;
}

/** 세로로 쌓기 — 폭 maxW · 높이 maxH 안에서 가장 크게. */
export function stack(items: (Pic | Unit)[], maxW: number, maxH: number, same: boolean): Laid | null {
  const units = asUnits(items);
  if (!units.length) { return { placed: [], w: 0, h: 0, t: 0 }; }
  function lay(v: number): Omit<Laid, 't'> {
    let y = 0, w = 0, out: PlacedPic[] = [];
    units.forEach(function (u, i) {
      const r = placeRow([u], v, same, y + (i ? GAP : 0));
      out = out.concat(r.placed);
      y += r.h + (i ? GAP : 0);
      w = Math.max(w, r.w);
    });
    return { placed: out, w: w, h: y };
  }
  const t = search(tCap(units, same), function (v) { const r = lay(v); return r.w <= maxW && r.h <= maxH; });
  return t > 0 ? { ...lay(t), t: t } : null;
}

/** 여러 칸을 값 v 로 위에서부터 놓아 본다. `over` 는 폭 W 를 넘는 묶음이 있다는 뜻이다. */
function layShelves(list: Group[], v: number, W: number, same: boolean, bare: boolean): Shelves {
  let y = 0, wMax = 0, over = false;
  const out: PlacedPic[] = [], slots: SlotBox[] = [];
  list.forEach(function (g, gi) {
    if (gi) { y += GAP; }
    const top = y;
    let x = 0, rowH = 0, slotW = 0;
    if (!bare) { y += HEAD; }
    g.units.forEach(function (u) {
      const bl = block(u, v, same);
      if (bl.w > W) { over = true; }
      if (x > 0 && x + GAP + bl.w > W) { y += rowH + GAP; x = 0; rowH = 0; }
      const x0 = x ? x + GAP : 0;
      out.push(...unitPics(u, bl, x0, y));
      x = x0 + bl.w;
      rowH = Math.max(rowH, bl.h);
      slotW = Math.max(slotW, x);
    });
    y += rowH;
    slots.push({ key: g.key, x: 0, y: top, w: slotW, h: y - top });
    wMax = Math.max(wMax, slotW);
  });
  return { placed: out, slots: slots, w: wMax, h: y, t: v, over: over };
}

/**
 * 여러 칸(group)을 위에서부터 — 칸마다 머리(HEAD)를 두고 묶음을 줄로 채운다(넘치면 다음 줄). 모든 칸이 같은 t 를 쓴다.
 * bare 면 머리 자리를 두지 않는다. hi 는 t 의 위 한계다. 주 그림보다 나머지가 커지지 않게 할 때 준다.
 */
export function shelves(groups: Group[], W: number, H: number, same: boolean, bare = false, hi = 0): Shelves | null {
  const list = groups.filter(function (g) { return g.units.length > 0; });
  if (!list.length) { return { placed: [], slots: [], w: 0, h: 0, t: 0 }; }
  const cap = tCap(list.flatMap(function (g) { return g.units; }), same);
  const t = search(hi > 0 ? Math.min(hi, cap) : cap, function (v) { const r = layShelves(list, v, W, same, bare); return !r.over && r.h <= H; });
  return t > 0 ? layShelves(list, t, W, same, bare) : null;
}

/** 빈 사각형 f 에 묶음이 들어가는 크기. 묶음이 없으면 넓이로 견준다. */
function sizeIn(f: Box, groups: Group[], same: boolean): number {
  if (!groups.length) { return f.w * f.h; }
  const sh = shelves(groups, f.w, f.h, same);
  return sh ? sh.t : 0;
}

/**
 * 칸 안에 장애물(고정 그림 · 잠긴 글자)이 있으면 그것을 뺀 빈 사각형(넓은 넷) 중 묶음이 가장 크게 들어가는 곳. 없으면 칸 그대로.
 * 틀 전체를 빈 사각형 하나로 옮기면 그림이 다 작아지므로 큰 그림 칸만 비켜 간다.
 */
export function room(x: number, y: number, w: number, h: number, obstacles: Obstacle[], groups: Group[], same: boolean): Box {
  const box = { x: x, y: y, w: w, h: h };
  const obs = obstacles.filter(function (b) { return b.x < x + w && x < b.x + b.w && b.y < y + h && y < b.y + b.h; });
  if (!obs.length) { return box; }
  const wide = obs.some(function (b) { return b.corner; }) ? 0.97 : 1;   // 발주 리스트 칸 옆: 배율이 3% 안이면 넓은 칸을 쓴다(칸 밑을 비우지 않게)
  let top: { t: number; room: Box } | null = null;
  const free = freeRects({ x0: x, y0: y, x1: x + w, y1: y + h }, obs, GAP).sort(function (a, b) { return b.w * b.h - a.w * a.h; });
  for (const f of free.slice(0, 4)) {
    const t = sizeIn(f, groups, same);
    if (!top || t > top.t * (f.w * f.h > top.room.w * top.room.h ? wide : 1 / wide)) { top = { t: t, room: f }; }
  }
  return top ? top.room : box;
}

/** 그림을 r 줄로 — 순서대로 두고 줄 폭(같은 배율이면 원본 폭, 아니면 가로세로 비)을 고르게 끊는다. 줄마다 한 묶음이다. */
export function rows(items: (Pic | Unit)[], r: number, same: boolean): Unit[] {
  const list = asUnits(items);
  const wOf = function (u: Unit): number { return u.members.reduce(function (s, m) { return s + (same ? m.nw : m.nw / m.nh); }, 0); };
  const total = list.reduce(function (s, u) { return s + wOf(u); }, 0), out: Unit[] = [];
  let cur: Pic[] = [], acc = 0;
  list.forEach(function (u) {
    const w = wOf(u);
    if (cur.length && out.length < r - 1 && acc + w / 2 > total * (out.length + 1) / r) { out.push({ members: cur }); cur = []; }
    cur = cur.concat(u.members);
    acc += w;
  });
  if (cur.length) { out.push({ members: cur }); }
  return out;
}

/**
 * 틀을 잴 칸 — 종이 칸 그대로에, 장애물이 있으면 그것을 뺀 빈 사각형 중 넓은 셋을 더한다. 종이 칸에서 잰 틀은 장애물에
 * 닿지 않을 때만 남는다(hits). 큰 그림 칸이 고정 그림을 비켜 가면(room) 틀을 통째로 옮기지 않아도 된다.
 */
export function areas(full: Area, obs: Obstacle[]): Area[] {
  if (!obs.length) { return [full]; }
  return [full].concat(freeRects(full, obs, GAP).map(function (f) { return { x0: f.x, y0: f.y, x1: f.x + f.w, y1: f.y + f.h }; })
    .filter(function (a) { return a.x0 !== full.x0 || a.y0 !== full.y0 || a.x1 !== full.x1 || a.y1 !== full.y1; })
    .sort(function (a, b) { return (b.x1 - b.x0) * (b.y1 - b.y0) - (a.x1 - a.x0) * (a.y1 - a.y0); })
    .slice(0, obs.some(function (b) { return !b.corner; }) ? 3 : 1));   // 발주 리스트 칸만 있으면 종이 칸이 비켜 가니 하나만 더 잰다
}

/** 놓은 것이 장애물에 닿는가. */
export function hits(r: Draft, obs: Obstacle[]): boolean {
  return obs.some(function (b) { return r.moves.some(function (m) { return m.x < b.x + b.w && b.x < m.x + m.w && m.y < b.y + b.h && b.y < m.y + m.h; }); });
}

/** 글자 상자를 왼쪽부터 놓고, 폭 W 를 넘으면 줄을 바꾼다(특이 사항 딱지). */
export function flow(boxes: NamedSize[], W: number, gap: number): { placed: Move[]; w: number; h: number } {
  const g = gap > 0 ? gap : 8, out: Move[] = [];
  let x = 0, y = 0, rowH = 0, w = 0;
  boxes.forEach(function (b) {
    if (x > 0 && x + b.w > W) { y += rowH + g; x = 0; rowH = 0; }
    out.push({ id: b.id, x: x, y: y, w: b.w, h: b.h });
    x += b.w + g;
    rowH = Math.max(rowH, b.h);
    w = Math.max(w, x - g);
  });
  return { placed: out, w: w, h: out.length ? y + rowH : 0 };
}

/**
 * 칸 A 의 오른쪽 위를 차지한 발주 리스트 칸의 폭 + GAP, 없으면 0.
 * 위 띠와 오른쪽 위의 자재 · 특이 · 강조는 그 앞에서 끝난다. 그림 칸은 room 이 비켜 간다.
 */
export function corner(inp: Pick<Inputs, 'obstacles'>, A: Area): number {
  const c = inp.obstacles.find(function (b) { return b.corner && b.x < A.x1 && b.x + b.w >= A.x1 && b.y <= A.y0 && b.y + b.h > A.y0; });
  return c ? A.x1 - c.x + GAP : 0;
}

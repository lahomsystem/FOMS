/**
 * 그림을 놓을 자리를 셈한다. 화면은 건드리지 않는다.
 * 큰 그림은 줄마다 왼쪽부터 놓고 장애물은 비켜 간다. 나머지는 빈 칸을 겹치는 큰 네모들로 들고 있다가 그 안에 넣는다.
 */
import type { Box } from '../core/types';

/** 놓는 칸. 왼쪽 위와 오른쪽 아래. */
export interface Area { x0: number; y0: number; x1: number; y1: number }

/** 원본 크기를 아는 그림. */
export interface Member { id: string; nw: number; nh: number }

/** 놓은 그림. */
export interface Placed extends Box { id: string }

type Segment = [from: number, to: number];

/** 떨어지지 않게 함께 놓는 그림들. */
interface Group { members: Member[] }

/** 줄마다 놓은 결과. */
export interface Shelves<Unit> {
  placed: Placed[];
  rowH: number;
  bottom: number;
  /** 줄마다 그림이 차지한 띠. */
  bands: Box[];
  /** 줄에 못 들어간 묶음. */
  rest: Unit[];
}

/** 놓고 있는 줄 하나. */
interface Row { band: Box; top: number; items: Placed[] }

/** 다음 그림을 놓을 자리. `segs` 는 이 줄의 빈 구간이고 `si` 는 그 가운데 지금 채우는 것이다. */
interface Cursor { x: number; y: number; segs: Segment[]; si: number }

/** 줄을 놓는 조건. */
interface Shelf { area: Area; obstacles: Box[]; rowH: number; gap: number }

const MIN_FREE = 8; // 이보다 얇은 빈 칸은 버린다

/** 두 네모가 겹치는가. 맞닿기만 한 것은 겹친 것이 아니다. */
export function hit(a: Box, b: Box): boolean {
  return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
}

/** 가로 띠 [y, y+h] 에서 장애물을 뺀 빈 구간 [[x0, x1], …] (왼쪽부터). */
export function segments(area: Area, y: number, h: number, obstacles: Box[]): Segment[] {
  let segs: Segment[] = [[area.x0, area.x1]];
  obstacles.forEach(function (o) {
    if (!(o.y < y + h && y < o.y + o.h)) { return; }
    const next: Segment[] = [];
    segs.forEach(function (s) {
      if (o.x >= s[1] || o.x + o.w <= s[0]) { next.push(s); return; }
      if (o.x > s[0]) { next.push([s[0], o.x]); }
      if (o.x + o.w < s[1]) { next.push([o.x + o.w, s[1]]); }
    });
    segs = next;
  });
  return segs;
}

/** 줄마다 그 줄에서 가장 높은 그림 높이로 줄이고, 장애물에 안 걸리면 윗줄 바로 아래로 당긴다(그림은 줄 바닥에 맞춤). */
function compact(rows: Row[], obstacles: Box[], gap: number): number | null {
  let prev: number | null = null;
  rows.forEach(function ({ band: b, items }) {
    let hk = 0, y = b.y;
    items.forEach(function (p) { hk = Math.max(hk, p.h); });
    if (prev != null && prev + gap < y) {
      const ny = prev + gap;
      const free = items.every(function (p) {
        const r = { x: p.x, y: ny + hk - p.h, w: p.w, h: p.h };
        return !obstacles.some(function (o) { return hit(r, o); });
      });
      if (free) { y = ny; }
    }
    items.forEach(function (p) { p.y = Math.round(y + hk - p.h); });
    b.y = Math.round(y); b.h = hk;
    prev = b.y + hk;
  });
  return prev;
}

/** 배율 s 로 그린 길이. 아무리 줄여도 1px 은 된다. */
function scaled(length: number, s: number): number { return Math.max(1, Math.round(length * s)); }

/** y 에서 시작하는 줄의 맨 왼쪽 빈자리. */
function lineStart(shelf: Shelf, y: number): Cursor {
  const segs = segments(shelf.area, y, shelf.rowH, shelf.obstacles);
  return { x: segs[0] ? segs[0][0] : shelf.area.x0, y: y, segs: segs, si: 0 };
}

/** 폭 uw 가 들어갈 자리를 이 줄에서, 없으면 아랫줄에서 찾는다. 칸 아래로 넘치면 null. */
function seek(shelf: Shelf, from: Cursor, uw: number): Cursor | null {
  let at = from;
  for (let guard = 0; !(at.y + shelf.rowH > shelf.area.y1 || guard > 60); guard++) {
    while (at.si < at.segs.length && at.x + uw > at.segs[at.si]![1]) {
      at.si++;
      if (at.si < at.segs.length) { at.x = Math.max(at.x, at.segs[at.si]![0]); }
    }
    if (at.si < at.segs.length) { return at; }
    at = lineStart(shelf, at.y + shelf.rowH + shelf.gap);   // 다음 줄
  }
  return null;
}

/** 묶음 하나를 지금 자리에 놓고 자리를 오른쪽으로 옮긴다. */
function putUnit(shelf: Shelf, at: Cursor, rows: Row[], unit: Group, s: number): void {
  let row = rows[rows.length - 1];
  if (!row || row.top !== at.y) {
    row = { band: { x: Math.round(at.x), y: Math.round(at.y), w: 0, h: shelf.rowH }, top: at.y, items: [] };
    rows.push(row);
  }
  for (const m of unit.members) {
    const ww = scaled(m.nw, s), hh = scaled(m.nh, s);
    row.items.push({ id: m.id, x: Math.round(at.x), y: Math.round(at.y + shelf.rowH - hh), w: ww, h: hh });
    at.x += ww + shelf.gap;
  }
  row.band.w = Math.round(at.x - shelf.gap) - row.band.x;
  at.x += shelf.gap;   // 모듈 사이는 짝 사이보다 조금 더 띄운다
}

/**
 * 모듈 묶음을 같은 픽셀 배율 s 로 줄마다 왼쪽부터 놓는다. 자리 찾기는 가장 높은 그림 높이의 띠로 하고,
 * 다 놓은 뒤 줄마다 제 높이로 줄여 위로 당긴다. 그림은 줄 바닥에 맞춘다. 묶음은 줄을 넘겨 가르지 않는다.
 * units 는 놓는 순서대로 준다. gap 은 짝 안 간격이고, 묶음 사이는 그 두 배다. 칸 아래로 넘치면 null.
 * spill 이면 넘치는 묶음부터 끝까지를 rest 로 돌려준다(남은 빈 칸에 같은 배율로 놓으라고) — 하나도 못 놓으면 null.
 */
export function shelves<Unit extends Group>(units: Unit[], s: number, area: Area, obstacles: Box[], y0: number, gap: number,
  spill?: boolean): Shelves<Unit> | null {
  const shelf: Shelf = { area: area, obstacles: obstacles, rowH: 0, gap: gap }, rows: Row[] = [];
  units.forEach(function (u) { u.members.forEach(function (m) { shelf.rowH = Math.max(shelf.rowH, scaled(m.nh, s)); }); });
  let at = lineStart(shelf, y0), rest: Unit[] = [];
  for (const [k, unit] of units.entries()) {
    const uw = unit.members.reduce(function (sum, m) { return sum + scaled(m.nw, s); }, 0) + gap * (unit.members.length - 1);
    const spot = seek(shelf, at, uw);
    if (!spot) {
      if (!spill || !k) { return null; }
      rest = units.slice(k);
      break;
    }
    at = spot;
    putUnit(shelf, at, rows, unit, s);
  }
  const bottom = compact(rows, obstacles, gap) ?? y0;
  return { placed: rows.flatMap(function (row) { return row.items; }), rowH: shelf.rowH, bottom: bottom,
    bands: rows.map(function (row) { return row.band; }), rest: rest };
}

/** 묶음이 모두 줄에 들어가는 가장 큰 배율(hi 이하, 이분 탐색). 묶음이 없으면 hi, 하나도 안 되면 0. */
export function maxScale(units: Group[], area: Area, obstacles: Box[], y0: number, gap: number, hi: number): number {
  const fits = function (s: number): boolean { return !!shelves(units, s, area, obstacles, y0, gap); };
  if (!units.length || fits(hi)) { return hi; }
  let lo = 0.004;
  if (!fits(lo)) { return 0; }
  for (let k = 0; k < 18; k++) { const mid = (lo + hi) / 2; if (fits(mid)) { lo = mid; } else { hi = mid; } }
  return lo;
}

/** g 안에 f 가 통째로 드는가. */
function covers(g: Box, f: Box): boolean {
  return g.x <= f.x && g.y <= f.y && g.x + g.w >= f.x + f.w && g.y + g.h >= f.y + f.h;
}

/** 빈 사각형 목록에서 r 을 뺀다(최대 빈 사각형 방식). 얇은 칸·다른 칸 안에 든 칸은 버린다. */
export function cut(free: Box[], r: Box): Box[] {
  let out: Box[] = [];
  free.forEach(function (f) {
    if (!hit(f, r)) { out.push(f); return; }
    if (r.x > f.x) { out.push({ x: f.x, y: f.y, w: r.x - f.x, h: f.h }); }
    if (r.x + r.w < f.x + f.w) { out.push({ x: r.x + r.w, y: f.y, w: f.x + f.w - r.x - r.w, h: f.h }); }
    if (r.y > f.y) { out.push({ x: f.x, y: f.y, w: f.w, h: r.y - f.y }); }
    if (r.y + r.h < f.y + f.h) { out.push({ x: f.x, y: r.y + r.h, w: f.w, h: f.y + f.h - r.y - r.h }); }
  });
  out = out.filter(function (f) { return f.w > MIN_FREE && f.h > MIN_FREE; });
  return out.filter(function (f, i) {
    for (let j = 0; j < out.length; j++) {
      const g = out[j]!;
      if (j === i || !covers(g, f)) { continue; }
      const same = g.x === f.x && g.y === f.y && g.w === f.w && g.h === f.h;
      if (!same || j < i) { return false; }   // 똑같은 칸은 앞의 것 하나만 남긴다
    }
    return true;
  });
}

/** 칸 전체에서 장애물·놓인 그림(pad 만큼 띄움)을 뺀 빈 사각형 목록. */
export function freeRects(area: Area, blocks: Box[], pad?: number): Box[] {
  const p = pad || 0;
  let free = [{ x: area.x0, y: area.y0, w: area.x1 - area.x0, h: area.y1 - area.y0 }];
  blocks.forEach(function (b) { free = cut(free, { x: b.x - p, y: b.y - p, w: b.w + 2 * p, h: b.h + 2 * p }); });
  return free;
}

/** 앞 칸부터 견주어 a 가 먼저인가. 똑같으면 아니다. */
function isBefore(a: number[], b: number[]): boolean {
  for (let i = 0; i < a.length; i++) {
    if (a[i]! < b[i]!) { return true; }
    if (a[i]! > b[i]!) { return false; }
  }
  return false;
}

/** 빈 칸을 고르는 법: 'left' = 가장 왼쪽(사진을 한쪽에 모음), 'fit' = 가장 꼭 맞는 칸(입체·평면), 'top' = 가장 위(작은 그림끼리). */
export type PickMode = 'left' | 'fit' | 'top';

/** ww×hh 가 들어가는 빈 칸 하나를 고른다. 없으면 null. */
export function pick(free: Box[], ww: number, hh: number, mode: PickMode): Box | null {
  let best: Box | null = null, key: number[] | null = null;
  for (const f of free) {
    if (f.w < ww || f.h < hh) { continue; }
    const k = mode === 'left' ? [f.x, f.y] : (mode === 'fit' ? [f.w * f.h - ww * hh, f.y, f.x] : [f.y, f.x]);
    if (!key || isBefore(k, key)) { best = f; key = k; }   // 똑같으면 앞의 칸
  }
  return best ? { x: best.x, y: best.y, w: ww, h: hh } : null;
}

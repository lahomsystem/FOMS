/**
 * 그림 종류 딱지를 놓을 자리를 고른다. 치수 글자와 선, 양식 칸, 먼저 놓은 딱지를 덜 가리는 곳을 찾는다.
 */
import type { Box, Size } from '../core/types';
import { readSmall, type Picture } from './pixels';

/** 그림을 칸칸이 나눠 잰 잉크 지도. 값은 0(바탕)에서 1(검정)까지다. */
export interface Ink {
  w: number;
  h: number;
  /** 모든 잉크. */
  v: number[];
  /** 글자 같은 잉크. 길게 이어진 선은 뺐다. */
  t?: number[];
}

/** 시트에 놓인 그림 한 장. */
export interface SeenPicture { id: string; r: Box; ink: Ink | null }

/** 자리를 찾아 줄 딱지. 크기는 모두 도면 좌표다. */
export interface BadgeItem {
  /** 딱지가 붙을 그림. */
  id: string;
  /** 긴 글의 폭. */
  fw: number;
  /** 짧은 글의 폭. */
  sw: number;
  /** 높이. */
  bh: number;
  /** 그림 틀과 띄우는 틈. */
  g?: number;
  /** 사진에는 치수가 없어 제 사진은 덮어도 된다. */
  photo?: boolean;
}

/** 고른 자리. `short` 면 짧은 글을 보인다. */
export interface BadgeSpot extends Box { short: boolean }

/** 자리의 값을 매길 때 보는 것. 딱지 둘레에 있는 것만 담는다. */
interface Around { id: string; photo: boolean; pics: SeenPicture[]; blocks: Box[]; placed: Box[]; bounds: Size }

const SIDE = 256;
const CELL = 4;
const RUN = 12;
const LINE_D = 0.25; // 줄인 그림에서 진하기 0.25 이상인 잉크가 가로·세로로 12점 넘게 이어지면 선(글자 아님)
const W_BADGE = 300;
const W_BLOCK = 60;
const W_OUT = 1000;
const W_TEXT = 120;
const W_TEXT_OTHER = 150;
const W_INK = 5;
const W_INK_OTHER = 10;
const W_PIC = 0.3;
const W_PIC_OTHER = 1;
const W_INK_PHOTO = 0.5;
const SHORT_COST = 0.4; // 짧은 글은 긴 글 넓이의 0.4 만큼 손해로 친다(가리는 게 그보다 크면 짧은 글)
const ORDER_COST = 0.02; // 뒤 후보 한 칸마다 긴 글 넓이의 0.02
const MIN_SCALE = 0.8; // 줌을 줄여도 딱지는 화면에서 80% 까지만 준다(글자 9.6px)
const UNKNOWN_T = 0.25; // 잉크 지도가 없는 그림(아직 못 읽었거나 돌린 그림)은 넓이의 이만큼을 글자로 본다

function overlap(a0: number, a1: number, b0: number, b1: number): number { return Math.max(0, Math.min(a1, b1) - Math.max(a0, b0)); }

/** 네모 [x0, x1]×[y0, y1] 에 든 잉크 넓이. 칸마다 진하기에 겹친 넓이를 곱해 더한다. */
function inkUnder(g: Ink, values: number[], r: Box, x0: number, y0: number, x1: number, y1: number): number {
  let cw = r.w / g.w, ch = r.h / g.h, sum = 0;
  const i0 = Math.max(0, Math.floor((x0 - r.x) / cw)), i1 = Math.min(g.w - 1, Math.floor((x1 - r.x) / cw));
  const j0 = Math.max(0, Math.floor((y0 - r.y) / ch)), j1 = Math.min(g.h - 1, Math.floor((y1 - r.y) / ch));
  for (let j = j0; j <= j1; j++) {
    const oy = overlap(y0, y1, r.y + j * ch, r.y + (j + 1) * ch);
    for (let i = i0; oy > 0 && i <= i1; i++) {
      const v = values[j * g.w + i]!;
      if (v > 0) { sum += v * oy * overlap(x0, x1, r.x + i * cw, r.x + (i + 1) * cw); }
    }
  }
  return sum;
}

/** 그림 한 장 안으로 자른 네모의 잉크 넓이. key 는 'v'(모든 잉크)나 't'(글자)이고, 글자 지도가 없으면 모든 잉크를 글자로 본다.
    잉크 지도가 없으면 잉크는 넓이 그대로, 글자는 넓이의 `UNKNOWN_T` 다. */
export function inkCover(pic: Omit<SeenPicture, 'id'>, x0: number, y0: number, x1: number, y1: number, key?: 'v' | 't'): number {
  const g = pic.ink, r = pic.r, values = g && (g[key || 'v'] || g.v);
  if (!g || !values || !(r.w > 0) || !(r.h > 0)) {
    return Math.max(0, x1 - x0) * Math.max(0, y1 - y0) * (key === 't' ? UNKNOWN_T : 1);
  }
  return inkUnder(g, values, r, x0, y0, x1, y1);
}

/** 딱지 자리 b 의 값 — 그림(글자·선 잉크)·양식 칸·글자 객체·먼저 놓은 딱지·시트 밖을 덮는 만큼.
    제 그림(ctx.id)보다 다른 그림을 덮는 값이 무겁다(남의 치수를 가리고, 딱지가 그 그림 것으로 읽힌다). */
function cost(b: Box, ctx: Around): number {
  let x1 = b.x + b.w, y1 = b.y + b.h, c = 0;
  c += W_OUT * (b.w * b.h - overlap(b.x, x1, 0, ctx.bounds.w) * overlap(b.y, y1, 0, ctx.bounds.h));
  ctx.pics.forEach(function (p) {
    const r = p.r, ox0 = Math.max(b.x, r.x), oy0 = Math.max(b.y, r.y);
    const ox1 = Math.min(x1, r.x + r.w), oy1 = Math.min(y1, r.y + r.h);
    if (!(ox1 > ox0 && oy1 > oy0)) { return; }
    const own = p.id === ctx.id, photo = own && ctx.photo;
    const wt = own ? (photo ? 0 : W_TEXT) : W_TEXT_OTHER, wi = own ? (photo ? W_INK_PHOTO : W_INK) : W_INK_OTHER;
    c += (own ? W_PIC : W_PIC_OTHER) * (ox1 - ox0) * (oy1 - oy0) + wi * inkCover(p, ox0, oy0, ox1, oy1, 'v') +
      (wt ? wt * inkCover(p, ox0, oy0, ox1, oy1, 't') : 0);
  });
  ctx.blocks.forEach(function (k) { c += W_BLOCK * overlap(b.x, x1, k.x, k.x + k.w) * overlap(b.y, y1, k.y, k.y + k.h); });
  ctx.placed.forEach(function (k) { c += W_BADGE * overlap(b.x, x1, k.x, k.x + k.w) * overlap(b.y, y1, k.y, k.y + k.h); });
  return c;
}

/** 후보 자리(왼쪽 위 점) — 높이: 위 바깥 · 틀에 걸침(딱지 30%·60% 가 그림 안) · 그림 안 위 · 그림 안 아래,
    줄마다 왼쪽 끝 · 오른쪽 끝 · 가운데. 앞 후보일수록 조금 싸다(ORDER_COST). */
function spots(r: Box, w: number, h: number, g: number): [number, number][] {
  const xs = [r.x + g, r.x + r.w - w - g, r.x + (r.w - w) / 2], out: [number, number][] = [];
  [r.y - h - g / 3, r.y - 0.7 * h, r.y - 0.4 * h, r.y + g, r.y + r.h - h - g].forEach(function (y) {
    xs.forEach(function (x) { out.push([x, y]); });
  });
  return out;
}

/** r 둘레(dx·dy 만큼 넓힌 칸)에 걸치는 것만 — 그림이 많아도 딱지마다 가까운 것만 견준다. */
function near<T extends Box | SeenPicture>(list: T[], r: Box, dx: number, dy: number): T[] {
  return list.filter(function (k) {
    const one: Box | SeenPicture = k, b = 'r' in one ? one.r : one;
    return b.x < r.x + r.w + dx && b.x + b.w > r.x - dx && b.y < r.y + r.h + dy && b.y + b.h > r.y - dy;
  });
}

/** 후보 가운데 가장 덜 가리는 자리. 값이 같으면 앞 후보가 이긴다. */
function bestSpot(it: BadgeItem, r: Box, ctx: Around): BadgeSpot {
  const g = it.g || 0, kinds = [{ w: it.fw, short: false }];
  let best = { x: 0, y: 0, w: 0, h: 0, short: false }, bestCost: number | null = null;
  if (it.sw > 0 && it.sw < it.fw) { kinds.push({ w: it.sw, short: true }); }
  kinds.forEach(function (k) {
    if (!k.short && kinds.length > 1 && it.fw > r.w) { return; }   // 그림 폭보다 긴 글은 짧은 글로
    const extra = (k.short ? SHORT_COST : 0) * it.fw * it.bh;
    spots(r, k.w, it.bh, g).forEach(function (s, n) {
      const b = { x: s[0], y: s[1], w: k.w, h: it.bh };
      const c = cost(b, ctx) + extra + n * ORDER_COST * it.fw * it.bh;
      if (bestCost === null || c < bestCost) { bestCost = c; best = { ...b, short: k.short }; }
    });
  });
  return best;
}

/** 딱지마다 자리를 정해 그림 id 로 돌려준다. 앞에 온 딱지가 먼저 고르고, 크기를 재지 못한 딱지는 뺀다. */
export function place(pics: SeenPicture[], items: BadgeItem[], blocks: Box[], bounds?: Size): Record<string, BadgeSpot> {
  const byId: Record<string, SeenPicture> = {}, placed: Box[] = [], out: Record<string, BadgeSpot> = {};
  const bnd = bounds || { w: 1e9, h: 1e9 };
  pics.forEach(function (p) { byId[p.id] = p; });
  items.forEach(function (it) {
    const p = byId[it.id], g = it.g || 0;
    if (!p || !(it.fw > 0) || !(it.bh > 0)) { return; }
    const dx = it.fw + 2 * g, dy = it.bh + 2 * g;
    const best = bestSpot(it, p.r, { id: it.id, photo: !!it.photo, pics: near(pics, p.r, dx, dy), blocks: near(blocks, p.r, dx, dy),
      placed: near(placed, p.r, dx, dy), bounds: bnd });
    placed.push(best);
    out[it.id] = { x: Math.round(best.x), y: Math.round(best.y), w: best.w, h: best.h, short: best.short };
  });
  return out;
}

/** 한 방향으로 훑어, 이어진 잉크가 `RUN` 점을 넘으면 선으로 적는다. at(줄, 자리) 은 점 번호다. */
function markRuns(d: number[], line: number[], len: number, cnt: number, at: (row: number, spot: number) => number): void {
  const mark = function (q: number, from: number, to: number): void {
    for (let m = from; m < to; m++) { line[at(q, m)] = 1; }
  };
  for (let q = 0; q < cnt; q++) {
    let s = 0;
    for (let p = 0; p <= len; p++) {
      if (p < len && d[at(q, p)]! >= LINE_D) { continue; }
      if (p - s > RUN) { mark(q, s, p); }
      s = p + 1;
    }
  }
}

/** 점마다의 진하기. 밝기 170 이하는 1 이고, 투명한 곳은 바탕으로 본다. */
function darkness(px: ArrayLike<number>, n: number): number[] {
  const d: number[] = [];
  for (let k = 0; k < n; k++) {
    const a = px[k * 4 + 3]! / 255;
    const lum = (px[k * 4]! * 299 + px[k * 4 + 1]! * 587 + px[k * 4 + 2]! * 114) / 1000 * a + 255 * (1 - a);
    d.push(Math.min(1, Math.max(0, (255 - lum) / 85)));
  }
  return d;
}

/** 줄인 그림의 점 → 잉크 지도. 칸마다 가장 진한 점을 적는다.
    글자 지도에서는 가로나 세로로 길게 이어진 잉크(치수선 · 외곽선 · 빗금 판)를 뺀다. */
export function inkFromPixels(px: ArrayLike<number> | null, w: number, h: number): Required<Ink> | null {
  if (!px || !(w > 0) || !(h > 0) || px.length < w * h * 4) { return null; }
  const gw = Math.ceil(w / CELL), gh = Math.ceil(h / CELL), d = darkness(px, w * h);
  const v = new Array<number>(gw * gh).fill(0), t = v.slice(), line = new Array<number>(w * h).fill(0);
  markRuns(d, line, w, h, function (q, p) { return q * w + p; });   // 가로
  markRuns(d, line, h, w, function (q, p) { return p * w + q; });   // 세로
  d.forEach(function (dark, k) {
    const c = Math.floor(Math.floor(k / w) / CELL) * gw + Math.floor(k % w / CELL);
    if (dark > v[c]!) { v[c] = dark; }
    if (!line[k] && dark > t[c]!) { t[c] = dark; }
  });
  return { w: gw, h: gh, v: v, t: t };
}

/** 그림마다 한 번만 잰 잉크 지도. 읽지 못한 그림은 null 이다. */
const inks = new WeakMap<Picture, Ink | null>();

/** 이미 재 본 그림인가. */
export function hasInk(src: Picture): boolean { return inks.has(src); }

/** 불러온 그림이나 뒤집어 그린 canvas 의 잉크 지도. 아직 불러오지 않았으면 null 이고 다음에 다시 잰다. */
export function inkGrid(src: Picture | null | undefined): Ink | null {
  if (!src) { return null; }
  const known = inks.get(src);
  if (known !== undefined) { return known; }
  let out: Ink | null = null;
  try {
    const small = readSmall(src, SIDE, true);
    if (!small) { return null; }
    out = inkFromPixels(small.data, small.w, small.h);
  } catch (e) {
    out = null;   // 다른 출처 그림처럼 읽지 못하면 가득 찬 것으로 본다
  }
  inks.set(src, out);
  return out;
}

/** 딱지의 화면 크기 배율. 100% 이상이면 1 이고, 그 아래에서는 줌을 따라 `MIN_SCALE` 까지 준다. CSS 의 `.dws-pbadge` 와 같은 식이다. */
export function badgeScale(zoom: number): number { return (zoom > 0 && zoom < 1) ? Math.max(MIN_SCALE, zoom) : 1; }

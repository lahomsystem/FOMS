/** 큰 그림 줄을 놓고 남은 빈 칸에 나머지 그림을 넣는다. */
import type { Box } from '../core/types';
import { block, GAP, MAX_UP, textPx, type Block, type Context, type Frame } from './layout-context';
import { unitH, type Kind, type Unit } from './layout-groups';
import { cut, pick, type PickMode, type Placed, type Shelves } from './pack';

const SHRINK = [1, 0.8, 0.64, 0.5]; // 남은 칸 그림이 다 안 들어가면 그 그림들만 이만큼 줄여 다시 놓아 본다
/** 큰 그림 줄 높이에 대한 비율(큰 것부터). tight = 글자를 못 지킬 때만 더 줄여 보는 값 */
const RATIOS: Partial<Record<Kind | 'tight', number[]>> & Record<'iso' | 'tight', number[]> = {
  iso: [1, 0.9, 0.8, 0.7, 0.6, 0.5], plan: [1.25, 1.1, 1, 0.9, 0.8, 0.7, 0.6, 0.5], small: [0.6, 0.55, 0.5, 0.45, 0.4, 0.35],
  photo: [0.7, 0.6, 0.5, 0.45, 0.4, 0.35], tight: [0.3, 0.25, 0.2, 0.15, 0.1, 0.07]
};
const MODE: Partial<Record<Kind, PickMode>> = { iso: 'fit', plan: 'fit', small: 'top', photo: 'left' };

/** 남은 칸에 넣을 묶음. `fixed` 면 줄 배율을 그대로 쓴다. */
interface Want { unit: Unit; fixed?: boolean }

/** 남은 칸을 채우는 조건. */
interface FillRule {
  mainH: number;
  /** 줄 배율. */
  s: number;
  /** 글자와 사진의 하한을 지킨다. */
  strict: boolean;
  /** 줄 높이의 비율에 곱하는 값. */
  cap: number;
  /** 이만큼은 되게 하고 싶은 글자 크기(px). */
  floor: number;
}

function pad(r: Box, p: number): Box { return { x: r.x - p, y: r.y - p, w: r.w + 2 * p, h: r.h + 2 * p }; }

/** 묶음을 이 높이 밑으로는 줄이지 않는다 — 현장 사진은 photoMin, 글자가 있는 그림은 치수 글자가 px 가 되는 높이(확대 상한 안). */
function floorH(ctx: Context, u: Unit, px: number): number {
  const hN = unitH(u), need = Math.max.apply(null, u.members.map(function (m) {
    return m.label === '사진' ? ctx.photoMin : (px > 0 && m.tx > 0 && m.kind !== 'photo' ? px * hN / m.tx : 0); }));
  return Math.min(Math.ceil(need), Math.round(hN * MAX_UP));
}

/** 묶음에 써 볼 배율(큰 것부터). fixed 묶음은 줄 배율 그대로, 나머지는 줄 높이의 비율(× cap)로 —
    strict 면 floorH(글자 floor px · 사진 하한) 밑으로는 줄이지 않는다. */
function tryScales(ctx: Context, want: Want, rule: FillRule): number[] {
  const u = want.unit, hN = unitH(u), ratios = RATIOS[u.kind] || RATIOS.iso;
  if (want.fixed) { return [rule.s]; }
  const top = u.kind === 'other' ? Math.max(Math.round(hN * rule.s), floorH(ctx, u, ctx.minText)) : Infinity;   // 모르면 줄 배율만큼(글자는 지킴)
  const lo = rule.strict ? Math.min(floorH(ctx, u, rule.floor), top) : 0;
  return (rule.strict ? ratios : ratios.concat(RATIOS.tight)).map(function (r) {
    return Math.max(Math.min(Math.round(rule.mainH * r * rule.cap), Math.round(hN * MAX_UP), top), lo) / hN;
  });
}

/** 묶음 하나가 들어갈 크기와 빈 칸을 찾는다. 어느 배율로도 안 되면 null. */
function findRoom(ctx: Context, free: Box[], want: Want, rule: FillRule): { rect: Box; bl: Block } | null {
  const u = want.unit, areaW = ctx.area.x1 - ctx.area.x0, mode = want.fixed ? 'fit' : (MODE[u.kind] || 'fit');
  let last = -1;
  for (let sc of tryScales(ctx, want, rule)) {
    let bl = block(u, sc);
    const gaps = GAP * (bl.ws.length - 1);
    if (bl.w > areaW) { sc *= (areaW - gaps) / (bl.w - gaps); bl = block(u, sc); }
    if (bl.h === last) { continue; }
    last = bl.h;
    if (rule.strict && u.members.some(function (m) { return textPx(m, sc) < ctx.minText; })) { continue; }
    const rect = pick(free, bl.w, bl.h, mode);
    if (rect) { return { rect: rect, bl: bl }; }
  }
  return null;
}

/** 남은 빈 칸에 묶음을 차례로 넣는다. 하나라도 못 넣으면 null. */
function fill(ctx: Context, from: Box[], list: Want[], rule: FillRule): { placed: Placed[]; free: Box[] } | null {
  const placed: Placed[] = [];
  let free = from;
  for (const want of list) {
    const found = findRoom(ctx, free, want, rule);
    if (!found) { return null; }
    const { rect, bl } = found;
    let x = rect.x;
    want.unit.members.forEach(function (m, k) {
      placed.push({ id: m.id, x: x, y: rect.y + bl.h - bl.hs[k]!, w: bl.ws[k]!, h: bl.hs[k]! });
      x += bl.ws[k]! + GAP;
    });
    free = cut(free, pad(rect, GAP));
  }
  return { placed: placed, free: free };
}

/** 줄을 놓고 남은 칸에 나머지를 넣는다. 다 못 넣으면 그것들만 조금씩 줄여 다시 해 본다. */
export function fillRest(ctx: Context, cfg: Frame, sh: Pick<Shelves<Unit>, 'bands' | 'rest'>, mainH: number, s: number,
  strict: boolean): { placed: Placed[]; free: Box[] } | null {
  const free = sh.bands.reduce(function (left, b) { return cut(left, pad(b, GAP)); }, ctx.free0);
  const list = sh.rest.map(function (u): Want { return { unit: u, fixed: true }; })
    .concat(cfg.extra.concat(ctx.tail).map(function (u) { return { unit: u }; }));
  for (const floor of strict ? ctx.floors : ctx.floors.slice(0, 1)) {   // 글자 9.5px 로 먼저, 안 되면 하한까지
    for (const cap of SHRINK) {
      const got = fill(ctx, free, list, { mainH: mainH, s: s, strict: strict, cap: cap, floor: floor });
      if (got) { return got; }
    }
  }
  return null;
}

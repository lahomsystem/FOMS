/** 자동 배치가 틀을 재기 전에 한 번만 셈해 두는 것과, 틀마다 함께 쓰는 셈. */
import type { Box } from '../core/types';
import { unitH, type Groups, type Item, type Unit } from './layout-groups';
import { freeRects, type Area, type Member } from './pack';

export const GAP = 16;
export const MAX_UP = 1.25;
export const MIN_TEXT = 8;
const FALLBACK_H = 150; // 글자 크기를 하나도 모를 때만: 큰 그림 줄이 이보다 낮으면 '너무 작음'
const GOOD_TEXT = 9.5; // 남은 칸 그림은 먼저 치수 글자가 이만큼 되게 놓아 본다. 하한만 지키면 평면·입체가 너무 작아진다
export const PHOTO_MIN = 120; // 현장 사진 높이 하한. 없으면 그림이 많은 시트에서 사진이 우표만 해진다

export interface LayoutOptions {
  /** 자재표 자리. 비워 둔다. */
  reserve?: Box | null;
  /** 지킬 치수 글자 크기(px). */
  minText?: number;
  /** 글자를 지키는 틀이 있는지만 빨리 본다. */
  probe?: boolean;
}

/** 재 볼 틀. `rows` 는 줄에, `extra` 는 남은 칸에 놓는다. */
export interface Frame { rows: Unit[]; extra: Unit[] }

/** 묶음 하나를 놓을 크기. */
export interface Block { ws: number[]; hs: number[]; w: number; h: number }

export interface Context {
  g: Groups;
  area: Area;
  /** 비켜 갈 것. 자재표 자리도 든다. */
  blocks: Box[];
  variants: Frame[];
  /** 줄을 시작해 볼 y. */
  starts: number[];
  /** 아무것도 놓지 않았을 때의 빈 칸. */
  free0: Box[];
  byId: Record<string, Item>;
  minText: number;
  /** 자재표 자리를 뺀 넓이. */
  usable: number;
  tallest: number;
  hasRows: boolean;
  hasText: boolean;
  photoMin: number;
  good: number;
  /** 남은 칸 그림의 글자를 맞춰 볼 크기. 큰 것부터. */
  floors: number[];
  tail: Unit[];
}

function one(it: Item): Unit { return { kind: it.kind, members: [it], order: it.order }; }

/** 모두 줄에 둘 때도 종류를 모르는 그림 중 키가 유난히 다른 것(예: 이름이 늦은 휴대폰 사진)은 남은 칸으로 —
    같은 배율로 줄에 넣으면 그 한 장 때문에 모듈 그림이 다 작아진다. */
function coreRows(units: Unit[]): Frame {
  const hs = units.map(unitH).sort(function (a, b) { return a - b; });
  const med = hs[(hs.length - 1) >> 1] || 0, rows: Unit[] = [], out: Unit[] = [];
  units.forEach(function (u) {
    const h = unitH(u);
    (u.kind !== 'other' || (h >= 0.6 * med && h <= 1.6 * med) ? rows : out).push(u);
  });
  return { rows: rows, extra: out };
}

/** 줄에 둘 묶음과 남은 칸에 넣을 묶음을 가르는 방법들. 먼저 재 볼 것부터. */
function variantsOf(units: Unit[]): Frame[] {
  const front = units.filter(function (u) { return u.kind === 'front'; });
  const rest = units.filter(function (u) { return u.kind !== 'front'; });
  const variants = [coreRows(units)];
  if (front.length && rest.length) { variants.unshift({ rows: front, extra: rest }); }   // 입체·미분류 묶음은 남은 칸에
  return variants;
}

/** 칸 넓이에서 자재표 자리를 뺀 넓이. 채운 넓이는 여기에 견준다. */
function usableOf(area: Area, reserve: Box | null): number {
  const whole = (area.x1 - area.x0) * (area.y1 - area.y0);
  if (!reserve) { return whole; }
  return whole - Math.max(0, Math.min(area.x1, reserve.x + reserve.w) - Math.max(area.x0, reserve.x)) *
    Math.max(0, Math.min(area.y1, reserve.y + reserve.h) - Math.max(area.y0, reserve.y));
}

/** 놓을 그림과 칸을 재 둔다. */
export function context(g: Groups, area: Area, obstacles: Box[] | null, opts: LayoutOptions): Context {
  const reserve = opts.reserve || null, minText = opts.minText && opts.minText > 0 ? opts.minText : MIN_TEXT;
  const blocks = (obstacles || []).concat(reserve || []), good = Math.max(GOOD_TEXT, minText + 1.5);
  const starts = [area.y0], below = reserve ? reserve.y + reserve.h + GAP : area.y0;
  if (below < area.y1 && below > area.y0) { starts.push(below); }
  return { g: g, area: area, blocks: blocks, variants: variantsOf(g.units), starts: starts, free0: freeRects(area, blocks, 0),
    byId: Object.fromEntries(g.all.map(function (it) { return [it.id, it]; })),
    minText: minText, usable: Math.max(1, usableOf(area, reserve)), hasRows: g.units.length > 0, photoMin: PHOTO_MIN,
    tallest: g.all.reduce(function (top, it) { return Math.max(top, it.nh); }, 1),
    good: good, floors: opts.probe ? [0] : [good, 0],
    tail: g.plan.map(one).concat(g.small.map(one), g.photo.map(one)),
    hasText: g.all.some(function (it) { return it.tx > 0 && it.kind !== 'photo'; }) };
}

/** 배율 scale 로 놓았을 때의 치수 글자 크기. 글자를 모르거나 사진이면 따지지 않는다. */
export function textPx(it: Item, scale: number): number { return (it.tx > 0 && it.kind !== 'photo') ? it.tx * scale : Infinity; }

/** 묶음 하나를 배율 sc 로 놓을 크기 — 짝은 옆으로 붙인다. */
export function block(u: { members: Member[] }, sc: number): Block {
  const ws = u.members.map(function (m) { return Math.max(1, Math.round(m.nw * sc)); });
  const hs = u.members.map(function (m) { return Math.max(1, Math.round(m.nh * sc)); });
  return { ws: ws, hs: hs, w: ws.reduce(function (a, b) { return a + b; }, 0) + GAP * (ws.length - 1), h: Math.max.apply(null, hs) };
}

/** 글자 크기를 하나도 모르는데 큰 그림 줄이 너무 낮은가. */
export function isLow(ctx: Context, mainH: number): boolean { return !ctx.hasText && ctx.hasRows && mainH < FALLBACK_H; }

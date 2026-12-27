/**
 * 큰 그림 칸이 남긴 빈 사각형에 작은 칸(평면 · 상세)을 옮겨 넣는 셈. 화면은 건드리지 않는다.
 * 큰 그림이 높이나 폭에 막히면 칸 한쪽이 통째로 빈다. 작은 칸을 그리로 옮기면 띠와 기둥에 남은 칸도 커진다.
 * 옮겨서 그림이 더 작아지는 틀은 점수에서 진다. 옮긴 칸은 비율이 이상해 보이지 않게 큰 그림보다 크게 놓지 않는다.
 */
import type { Box } from '../core/types';
import { freeRects, hit, type Area } from '../part/pack';
import { HEAD_MIN_W, picsOf } from './layout-base';
import { GAP, HEAD, shelves, type Shelves } from './pack';
import type { Draft, Group, Inputs, Obstacle, Pic, PicSlot } from './types';

export const BLANK_W = 1;
export const PHOTO_H = 200;
const PHOTO_W = 0.5;

/** 고를 수 있는 모든 묶음. 빈 묶음이 맨 앞이다. */
export function subsets<T>(keys: readonly T[]): T[][] {
  let out: T[][] = [[]];
  keys.forEach(function (k) { out = out.concat(out.map(function (s) { return s.concat([k]); })); });
  return out;
}

/** 큰 그림 칸 안 막힌 자리 — 놓인 그림과 글자 · 칸 머리(최소 폭) · 장애물. */
function blocks(res: Draft, inp: Inputs, room: Box): Box[] {
  const out: Box[] = [];
  res.moves.forEach(function (m) { if (hit(m, room)) { out.push(m); } });
  res.slots.forEach(function (s) { if (hit(s, room)) { out.push({ x: s.x, y: s.y, w: Math.max(s.w, HEAD_MIN_W), h: HEAD }); } });
  inp.obstacles.forEach(function (b) { if (hit(b, room)) { out.push(b); } });
  return out;
}

function areaOf(list: Pic[]): number { return list.reduce(function (s, it) { return s + it.nw * it.nh; }, 0); }

/** 놓인 큰 그림의 크기. 같은 배율이면 가장 작은 배율, 아니면 가장 큰 높이다. 옮긴 칸은 이보다 크게 놓지 않는다. */
function bigScale(res: Draft, inp: Inputs, groups: Group[], same: boolean): number {
  const big = new Set(groups.flatMap(function (g) { return g.units; }).flatMap(function (u) { return u.members; }).map(function (m) { return m.id; }));
  let hi = same ? Infinity : 0;
  res.moves.forEach(function (m) {
    const it = inp.byId[m.id];
    if (big.has(m.id) && it && it.nh > 0) { hi = same ? Math.min(hi, m.h / it.nh) : Math.max(hi, m.h); }
  });
  return hi;
}

/** 빈 사각형 가운데 칸 하나가 가장 크게 들어가는 곳. */
function bestFree(free: Box[], group: Group, same: boolean, hi: number): { sh: Shelves; f: Box } | null {
  let top: { sh: Shelves; f: Box } | null = null;
  for (const f of free) {
    if (f.w < HEAD_MIN_W) { continue; }
    const sh = shelves([group], f.w, f.h, same, false, hi);
    if (sh && sh.placed.length && (!top || sh.t > top.sh.t)) { top = { sh: sh, f: f }; }
  }
  return top;
}

/** keys 의 칸을 room 안의 빈자리에 큰 칸부터 놓는다. 하나라도 못 놓으면 false 이고, 그때 틀은 버려야 한다. */
export function place(res: Draft, inp: Inputs, keys: PicSlot[], room: Box, same: boolean, groups: Group[]): boolean {
  if (!keys.length) { return true; }
  const hi = bigScale(res, inp, groups, same);
  if (!(hi > 0 && hi < Infinity)) { return false; }   // 큰 그림이 없으면 옮겨 넣을 칸도 없다
  const area = { x0: room.x, y0: room.y, x1: room.x + room.w, y1: room.y + room.h }, used = blocks(res, inp, room);
  const order = keys.slice().sort(function (a, b) { return areaOf(picsOf(inp, b)) - areaOf(picsOf(inp, a)); });
  const ok = order.every(function (key) {
    const group = { key: key, units: picsOf(inp, key).map(function (it) { return { members: [it] }; }) };
    const top = bestFree(freeRects(area, used, GAP), group, same, hi);
    if (!top) { return false; }
    const { sh, f } = top;
    sh.placed.forEach(function (p) {
      res.moves.push({ id: p.id, x: Math.round(f.x + p.x), y: Math.round(f.y + p.y), w: p.w, h: p.h });
    });
    sh.slots.forEach(function (s) {
      const b = { key: s.key, x: Math.round(f.x + s.x), y: Math.round(f.y + s.y), w: Math.round(s.w), h: Math.round(s.h) };
      res.slots.push(b);
      used.push({ x: b.x, y: b.y, w: Math.max(b.w, HEAD_MIN_W), h: b.h });
    });
    return true;
  });
  if (ok) { res.fillKeys = keys.slice(); res.fillRoom = room; }
  return ok;
}

/** 가장 큰 빈 사각형 넓이 ÷ 종이 칸 넓이(0~1). 그림 · 글자 · 칸 머리 · 장애물을 GAP 절반씩 띄워 뺀다. */
export function blank(res: Draft, area: Area, obstacles: Obstacle[]): number {
  const used: Box[] = [...res.moves, ...obstacles];
  let top = 0;
  res.slots.forEach(function (s) { used.push({ x: s.x, y: s.y, w: s.w, h: HEAD }); });
  freeRects(area, used, GAP / 2).forEach(function (f) { top = Math.max(top, f.w * f.h); });
  return top / ((area.x1 - area.x0) * (area.y1 - area.y0));
}

/**
 * 틀 점수에서 뺄 몫. 빈자리가 클수록, 사진이 PHOTO_H 보다 낮을수록 커진다. 사진은 '가장 작은 그림'에서 빠지므로
 * 따로 보지 않으면 빈자리를 채우며 기둥을 좁힐 때 사진만 한없이 작아진다.
 */
export function penalty(res: Draft, inp: Inputs): number {
  let photoH = Infinity;
  res.moves.forEach(function (m) { const it = inp.byId[m.id]; if (it && it.slot === 'photo') { photoH = Math.min(photoH, m.h); } });
  res.blank = blank(res, inp.full, inp.obstacles);
  return BLANK_W * res.blank + (photoH < PHOTO_H ? PHOTO_W * (1 - photoH / PHOTO_H) : 0);
}

// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 새 틀 — v2-fill. */

export const BLANK_W = 1;
export const PHOTO_H = 200;
const PHOTO_W = 0.5;

export function subsets(keys) {
  let out = [[]];
  (keys || []).forEach(function (k) { out = out.concat(out.map(function (s) { return s.concat([k]); })); });
  return out;
}

function hit(a, b) { return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h; }

/** 큰 그림 칸 안 막힌 자리 — 놓인 그림 · 칸 머리(최소 폭) · 장애물. */
function blocks(res, inp, room, headW) {
  const HEAD = window.FomsV2Pack.HEAD, out = [];
  res.moves.forEach(function (m) { if (hit(m, room)) { out.push(m); } });   // 그림 · 글자(자재 · 특이 · 강조 — 띠형은 종이 칸 전체에서 찾는다)
  res.slots.forEach(function (s) { if (hit(s, room)) { out.push({ x: s.x, y: s.y, w: Math.max(s.w, headW), h: HEAD }); } });
  (inp.obstacles || []).forEach(function (b) { if (hit(b, room)) { out.push(b); } });
  return out;
}

function areaOf(list) { return list.reduce(function (s, it) { return s + it.nw * it.nh; }, 0); }

export function place(res, inp, keys, room, same, groups) {
  let P = window.FomsV2Pack, PP = window.FomsPartPack, headW = window.FomsV2Layout.HEAD_MIN_W, big = {}, hi = same ? Infinity : 0;
  if (!keys || !keys.length) { return true; }
  if (!PP || !room) { return false; }
  (groups || []).forEach(function (g) { g.units.forEach(function (u) { u.members.forEach(function (m) { big[m.id] = true; }); }); });
  res.moves.forEach(function (m) {
    const it = inp.byId[m.id];
    if (big[m.id] && it && it.nh > 0) { hi = same ? Math.min(hi, m.h / it.nh) : Math.max(hi, m.h); }
  });
  if (!(hi > 0 && hi < Infinity)) { return false; }   // 큰 그림이 없으면 옮겨 넣을 칸도 없다
  const area = { x0: room.x, y0: room.y, x1: room.x + room.w, y1: room.y + room.h }, used = blocks(res, inp, room, headW);
  const order = keys.slice().sort(function (a, b) { return areaOf(inp[b]) - areaOf(inp[a]); });   // 큰 칸부터
  const ok = order.every(function (key) {
    let grp = [{ key: key, units: inp[key].map(function (it) { return { members: [it] }; }) }], top = null;
    PP.freeRects(area, used, P.GAP).forEach(function (f) {
      if (f.w < headW) { return; }
      const sh = P.shelves(grp, f.w, f.h, same, false, hi);
      if (sh && sh.placed.length && (!top || sh.t > top.sh.t)) { top = { sh: sh, f: f }; }
    });
    if (!top) { return false; }
    top.sh.placed.forEach(function (p) {
      res.moves.push({ id: p.id, x: Math.round(top.f.x + p.x), y: Math.round(top.f.y + p.y), w: p.w, h: p.h });
    });
    top.sh.slots.forEach(function (s) {
      const b = { key: s.key, x: Math.round(top.f.x + s.x), y: Math.round(top.f.y + s.y), w: Math.round(s.w), h: Math.round(s.h) };
      res.slots.push(b);
      used.push({ x: b.x, y: b.y, w: Math.max(b.w, headW), h: b.h });
    });
    return true;
  });
  if (ok) { res.fillKeys = keys.slice(); res.fillRoom = room; }
  return ok;
}

/** 가장 큰 빈 사각형 넓이 ÷ 종이 칸 넓이(0~1) — 틀 점수 벌점(v2-layout score). 그림 · 글자 · 칸 머리 · 장애물(고정 그림 · 남는 메모)을
    GAP 절반씩 띄워 뺀다. */
export function blank(res, area, obstacles) {
  let PP = window.FomsPartPack, P = window.FomsV2Pack, used = res.moves.concat(obstacles || []), top = 0;
  if (!PP) { return 0; }
  res.slots.forEach(function (s) { used.push({ x: s.x, y: s.y, w: s.w, h: P.HEAD }); });
  PP.freeRects(area, used, P.GAP / 2).forEach(function (f) { top = Math.max(top, f.w * f.h); });
  return top / ((area.x1 - area.x0) * (area.y1 - area.y0));
}

/** 틀 점수 벌점(v2-layout score — 고르게 쪽 틀만): 가장 큰 빈 사각형(res.blank) × BLANK_W + 사진이 PHOTO_H 보다 낮으면 모자란 만큼 ×
    PHOTO_W. 사진은 '가장 작은 그림'에서 빠져 빈자리 채우기가 기둥을 좁히며 사진을 160px 폭까지 줄였다. */
export function penalty(res, inp) {
  let photoH = Infinity;
  res.moves.forEach(function (m) { const it = inp.byId[m.id]; if (it && it.slot === 'photo') { photoH = Math.min(photoH, m.h); } });
  res.blank = blank(res, inp.full, inp.obstacles);
  return BLANK_W * res.blank + (photoH < PHOTO_H ? PHOTO_W * (1 - photoH / PHOTO_H) : 0);
}

// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 새 틀 — v2-pack. */

const GAP = 16;
const HEAD = 24;
const MAX_UP = 1.25;
const ITER = 32;

function unitH(u) { return Math.max.apply(null, u.members.map(function (m) { return m.nh; })); }

/** 묶음 하나를 값 t 로 놓을 크기. same 이면 t = 배율, 아니면 t = 묶음 높이(px). */
function block(u, t, same) {
  const sc = same ? t : t / unitH(u);
  const ws = u.members.map(function (m) { return Math.max(1, Math.round(m.nw * sc)); });
  const hs = u.members.map(function (m) { return Math.max(1, Math.round(m.nh * sc)); });
  return { ws: ws, hs: hs, sc: sc, w: ws.reduce(function (a, b) { return a + b; }, 0) + GAP * (ws.length - 1),
    h: Math.max.apply(null, hs) };
}

/** t 의 위 한계 — 원본의 MAX_UP 배까지. */
function tCap(units, same) {
  if (same) { return MAX_UP; }
  return MAX_UP * Math.min.apply(null, units.map(unitH));
}

function asUnits(items) { return (items || []).map(function (it) { return it.members ? it : { members: [it] }; }); }

/** 가장 큰 t 를 이분 탐색 — fits(t) 가 참인 가장 큰 값(0 이면 못 놓음). */
function search(hi, fits) {
  if (!(hi > 0)) { return 0; }
  if (fits(hi)) { return hi; }
  let lo = 0;
  for (let i = 0; i < ITER; i++) {
    const mid = (lo + hi) / 2;
    if (fits(mid)) { lo = mid; } else { hi = mid; }
  }
  return lo;
}

function placeRow(units, t, same, y0) {
  let x = 0, out = [], h = 0;
  units.forEach(function (u, i) {
    const bl = block(u, t, same);
    if (i) { x += GAP; }
    for (let k = 0, mx = x; k < u.members.length; mx += bl.ws[k] + GAP, k++) {
      out.push({ id: u.members[k].id, x: mx, y: y0 + bl.h - bl.hs[k], w: bl.ws[k], h: bl.hs[k], sc: bl.sc });
    }
    x += bl.w;
    h = Math.max(h, bl.h);
  });
  return { placed: out, w: x, h: h };
}

/** 한 줄에 가로로 — 폭 maxW · 높이 maxH 안에서 가장 크게. → { placed, w, h, t } */
function row(items, maxW, maxH, same) {
  const units = asUnits(items);
  if (!units.length) { return { placed: [], w: 0, h: 0, t: 0 }; }
  const t = search(tCap(units, same), function (v) {
    const r = placeRow(units, v, same, 0);
    return r.w <= maxW && r.h <= maxH;
  });
  if (!(t > 0)) { return null; }
  const r = placeRow(units, t, same, 0);
  r.t = t;
  return r;
}

/** 세로로 쌓기 — 폭 maxW · 높이 maxH 안에서 가장 크게. → { placed, w, h, t } */
function stack(items, maxW, maxH, same) {
  const units = asUnits(items);
  if (!units.length) { return { placed: [], w: 0, h: 0, t: 0 }; }
  function lay(v) {
    let y = 0, w = 0, out = [];
    units.forEach(function (u, i) {
      const r = placeRow([u], v, same, y + (i ? GAP : 0));
      out = out.concat(r.placed);
      y += r.h + (i ? GAP : 0);
      w = Math.max(w, r.w);
    });
    return { placed: out, w: w, h: y };
  }
  const t = search(tCap(units, same), function (v) { const r = lay(v); return r.w <= maxW && r.h <= maxH; });
  if (!(t > 0)) { return null; }
  const res = lay(t);
  res.t = t;
  return res;
}

/** 여러 칸(group)을 위에서부터 — 칸마다 머리(HEAD)를 두고 묶음을 줄로 채운다(넘치면 다음 줄).
    모든 칸이 같은 t(배율 · 높이)를 쓴다. bare = 머리 없이(bento 나머지 — 머리는 칸 전체 위에 하나). hi = t 위 한계(주 그림 막대 — 나머지가 주 그림보다 커지지 않게).
    → { placed, slots: [{key, x, y, w, h}], w, h, t } 또는 null */
function shelves(groups, W, H, same, bare, hi) {
  const list = (groups || []).filter(function (g) { return g.units && g.units.length; });
  if (!list.length) { return { placed: [], slots: [], w: 0, h: 0, t: 0 }; }
  let all = [];
  list.forEach(function (g) { all = all.concat(g.units); });
  function lay(v) {
    let y = 0, out = [], slots = [], wMax = 0, over = false;
    list.forEach(function (g, gi) {
      if (gi) { y += GAP; }
      let top = y, x = 0, rowH = 0, slotW = 0;
      if (!bare) { y += HEAD; }
      g.units.forEach(function (u) {
        const bl = block(u, v, same);
        if (bl.w > W) { over = true; }
        if (x > 0 && x + GAP + bl.w > W) { y += rowH + GAP; x = 0; rowH = 0; }
        const x0 = x ? x + GAP : 0;
        for (let k = 0, mx = x0; k < u.members.length; mx += bl.ws[k] + GAP, k++) {
          out.push({ id: u.members[k].id, x: mx, y: y + bl.h - bl.hs[k], w: bl.ws[k], h: bl.hs[k], sc: bl.sc });
        }
        x = x0 + bl.w;
        rowH = Math.max(rowH, bl.h);
        slotW = Math.max(slotW, x);
      });
      y += rowH;
      slots.push({ key: g.key, x: 0, y: top, w: slotW, h: y - top });
      wMax = Math.max(wMax, slotW);
    });
    return { placed: out, slots: slots, w: wMax, h: y, over: over };
  }
  const cap = hi > 0 ? Math.min(hi, tCap(all, same)) : tCap(all, same);
  const t = search(cap, function (v) { const r = lay(v); return !r.over && r.h <= H; });
  if (!(t > 0)) { return null; }
  const res = lay(t);
  res.t = t;
  return res;
}

/** 칸 (x, y, w, h) 안에 장애물(고정 그림 · 잠긴 글자)이 있으면 그것을 뺀 빈 사각형(넓은 넷) 중 묶음이 가장 크게 들어가는 곳
    → { x, y, w, h }(장애물이 없으면 칸 그대로). v2-layout 큰 그림 칸 — 틀 전체를 빈 사각형 하나로 옮기면 그림이 다 작아졌다. */
function room(x, y, w, h, obstacles, groups, same) {
  let box = { x: x, y: y, w: w, h: h }, top = null, P = window.FomsPartPack;
  const obs = (obstacles || []).filter(function (b) { return b.x < x + w && x < b.x + b.w && b.y < y + h && y < b.y + b.h; });
  if (!obs.length || !P) { return box; }
  const wide = obs.some(function (b) { return b.corner; }) ? 0.97 : 1;   // 발주 리스트 칸 옆: 배율이 3% 안이면 넓은 칸(칸 밑을 비우지 않게) — 11-03
  P.freeRects({ x0: x, y0: y, x1: x + w, y1: y + h }, obs, GAP).sort(function (a, b) { return b.w * b.h - a.w * a.h; })
    .slice(0, 4).forEach(function (f) {
      const t = groups.length ? (shelves(groups, f.w, f.h, same) || { t: 0 }).t : f.w * f.h;
      if (!top || t > top.t * (f.w * f.h > top.room.w * top.room.h ? wide : 1 / wide)) { top = { t: t, room: f }; }
    });
  return top ? top.room : box;
}

/** 그림을 r 줄로 — 순서대로 두고 줄 폭(같은 배율이면 원본 폭, 아니면 가로세로 비)을 고르게 끊는다. → [{ members }] 줄마다 한 묶음 */
function rows(items, r, same) {
  const list = asUnits(items), wOf = function (u) { return u.members.reduce(function (s, m) { return s + (same ? m.nw : m.nw / m.nh); }, 0); };
  let total = list.reduce(function (s, u) { return s + wOf(u); }, 0), out = [], cur = [], acc = 0;
  list.forEach(function (u) {
    const w = wOf(u);
    if (cur.length && out.length < r - 1 && acc + w / 2 > total * (out.length + 1) / r) { out.push({ members: cur }); cur = []; }
    cur = cur.concat(u.members);
    acc += w;
  });
  if (cur.length) { out.push({ members: cur }); }
  return out;
}

/** 틀을 잴 칸(꼴 { x0, y0, x1, y1 }) — 종이 칸 그대로 + 장애물이 있으면 그것을 뺀 빈 사각형 중 넓은 셋. 종이 칸에서 잰 틀은
    장애물에 닿지 않을 때만 남는다(hits) — 큰 그림 칸이 고정 그림을 비켜 가면(room) 틀을 통째로 옮기지 않아도 된다. */
function areas(full, obs) {
  if (!obs.length || !window.FomsPartPack) { return [full]; }
  return [full].concat(window.FomsPartPack.freeRects(full, obs, GAP).map(function (f) { return { x0: f.x, y0: f.y, x1: f.x + f.w, y1: f.y + f.h }; })
    .filter(function (a) { return a.x0 !== full.x0 || a.y0 !== full.y0 || a.x1 !== full.x1 || a.y1 !== full.y1; })
    .sort(function (a, b) { return (b.x1 - b.x0) * (b.y1 - b.y0) - (a.x1 - a.x0) * (a.y1 - a.y0); })
    .slice(0, obs.some(function (b) { return !b.corner; }) ? 3 : 1));   // 발주 리스트 칸만이면 종이 칸(corner 로 비켜 감) + 못 놓을 때 쓸 하나
}

function hits(r, obs) {
  return obs.some(function (b) { return r.moves.some(function (m) { return m.x < b.x + b.w && b.x < m.x + m.w && m.y < b.y + b.h && b.y < m.y + m.h; }); });
}

/** 글자 상자를 왼쪽부터 줄 바꿈 흐름으로(특이 사항 딱지). boxes = [{id, w, h}] → { placed, w, h } */
function flow(boxes, W, gap) {
  let g = gap > 0 ? gap : 8, x = 0, y = 0, rowH = 0, w = 0, out = [];
  (boxes || []).forEach(function (b) {
    if (x > 0 && x + b.w > W) { y += rowH + g; x = 0; rowH = 0; }
    out.push({ id: b.id, x: x, y: y, w: b.w, h: b.h });
    x += b.w + g;
    rowH = Math.max(rowH, b.h);
    w = Math.max(w, x - g);
  });
  return { placed: out, w: w, h: out.length ? y + rowH : 0 };
}

/** 칸 A 의 오른쪽 위를 차지한 고정 칸(장애물 corner: true — 발주 리스트 칸, v2-plan ORDER_BOX)의 폭 + GAP, 없으면 0.
    위 띠 · 오른쪽 위 자재 · 특이 · 강조가 그 앞에서 끝난다(그림 칸은 room 이 비켜 간다). 11-03 */
function corner(inp, A) {
  const c = (inp.obstacles || []).filter(function (b) { return b.corner && b.x < A.x1 && b.x + b.w >= A.x1 && b.y <= A.y0 && b.y + b.h > A.y0; })[0];
  return c ? A.x1 - c.x + GAP : 0;
}

export {};

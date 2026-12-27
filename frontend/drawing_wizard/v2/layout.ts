// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 새 틀 — v2-layout. */

const AREA = { x0: 53, y0: 53, x1: 1427, y1: 848 };
const COLGAP = 18;
const NOTE_PAD_X = 7;
const NOTE_PAD_Y = 3;
const STAMP_PAD = 10;
const NOTE_MIN_W = 300;
const UNSORTED_H = 170;
const UNSORTED_W = 200;
const HEAD_MIN_W = 132;
const MIN_TEXT = 8;
const CROWD_PCT = 0.6; // 나누기 권함: 치수 글자 8px 밑(V1 과 같은 기준) 또는 지금 양식 대비 60% 밑

function pk() { return window.FomsV2Pack; }

function sum(a) { return a.reduce(function (s, v) { return s + v; }, 0); }

function bomBlock(bom) {
  let x = 0, cols = bom.map(function (b, i) { const c = { id: b.id, x: x + (i ? COLGAP : 0), w: b.w, h: b.h }; x = c.x + b.w; return c; });
  return { cols: cols, w: x, h: bom.length ? Math.max.apply(null, bom.map(function (b) { return b.h; })) : 0 };
}

function noteFlow(notes, W) {
  return pk().flow(notes.map(function (n) { return { id: n.id, w: n.w + 2 * NOTE_PAD_X, h: n.h + 2 * NOTE_PAD_Y }; }), W, 8);
}

function stampBox(s) { return s ? { id: s.id, w: s.w + 2 * STAMP_PAD, h: s.h + 2 * STAMP_PAD } : null; }

function newRes(template) { return { template: template, moves: [], slots: [] }; }

function addPics(res, placed, ox, oy) {
  placed.forEach(function (p) { res.moves.push({ id: p.id, x: Math.round(ox + p.x), y: Math.round(oy + p.y), w: p.w, h: p.h }); });
}

function addSlot(res, key, x, y, w, h) { res.slots.push({ key: key, x: Math.round(x), y: Math.round(y), w: Math.round(w), h: Math.round(h) }); }

/** 자재표 칸(머리 + 열)과 특이 사항(머리 + 딱지 흐름)을 (x, y)에 놓는다. notesAt = 특이 칸 왼쪽 위(없으면 자재 아래). */
function putBom(res, inp, x, y) {
  const HEAD = pk().HEAD, b = bomBlock(inp.bom);
  if (!inp.bom.length) { return { w: 0, h: 0 }; }
  addSlot(res, 'bom', x, y, b.w, HEAD + b.h);
  b.cols.forEach(function (c) { res.moves.push({ id: c.id, x: Math.round(x + c.x), y: Math.round(y + HEAD), w: c.w, h: c.h }); });
  return { w: b.w, h: HEAD + b.h };
}

function putNotes(res, inp, x, y, W) {
  if (!inp.notes.length) { return { w: 0, h: 0 }; }
  const HEAD = pk().HEAD, f = noteFlow(inp.notes, W);
  addSlot(res, 'notes', x, y, W, HEAD + f.h);
  f.placed.forEach(function (p) {
    res.moves.push({ id: p.id, x: Math.round(x + p.x + NOTE_PAD_X), y: Math.round(y + HEAD + p.y + NOTE_PAD_Y), w: p.w - 2 * NOTE_PAD_X, h: p.h - 2 * NOTE_PAD_Y });
  });
  return { w: W, h: HEAD + f.h };
}

function putStamp(res, st, x, y) {
  if (!st) { return; }
  addSlot(res, 'stamp', x, y, st.w, st.h);
  res.moves.push({ id: st.id, x: Math.round(x + STAMP_PAD), y: Math.round(y + STAMP_PAD), w: st.w - 2 * STAMP_PAD, h: st.h - 2 * STAMP_PAD });
}

/** 큰 그림 칸 묶음 — 큰 그림이 있으면 [정면(main) · 입체(iso)], 없으면 [상세 · 평면]. 미분류는 늘 맨 뒤. */
function bigGroups(inp) {
  const g = [], hasUnits = inp.units.length > 0;
  function units(list) { return list.map(function (it) { return { members: [it] }; }); }
  if (hasUnits) {
    ['main', 'iso'].forEach(function (k) {
      const u = inp.units.filter(function (x) { return x.slot === k; });
      if (u.length) { g.push({ key: k, units: u }); }
    });
  } else {
    if (inp.detail.length) { g.push({ key: 'detail', units: units(inp.detail) }); }
    if (inp.plan.length) { g.push({ key: 'plan', units: units(inp.plan) }); }
  }
  return { groups: g, smallKeys: hasUnits ? ['detail', 'plan'] : [] };
}

/** 큰 그림 칸 + 미분류. 미분류 그림은 큰 그림과 배율을 나누지 않고 따로 둔다 — 같이 두면 사람이 종류를 고르기 전까지
    큰 그림이 반으로 작아졌다(로컬 실화면 2026-10-26). 맨 아래 낮은 줄(높이 UNSORTED_H 까지)과 오른쪽 좁은 기둥
    (폭 UNSORTED_W 까지)을 둘 다 재 보고 큰 그림이 크게 나오는 쪽. */
function putBig(res, inp, big, x, y, W, H, same) {
  const P = pk(), none = { placed: [], slots: [], t: Infinity };
  function lay(w, h) { return big.groups.length ? P.shelves(big.groups, w, h, same) : none; }
  function mark(w, h) { if (big.groups.length) { res.big = { x: x, y: y, w: w, h: h }; } }   // 큰 그림 칸 자리 — refine(bento)
  if (!inp.unsorted.length) {
    const only = lay(W, H);
    if (!only) { return false; }
    mark(W, H);
    addPics(res, only.placed, x, y);
    only.slots.forEach(function (s) { addSlot(res, s.key, x + s.x, y + s.y, s.w, s.h); });
    return true;
  }
  const below = P.row(inp.unsorted, W, UNSORTED_H - P.HEAD, same), side = P.stack(inp.unsorted, UNSORTED_W, H - P.HEAD, same);
  const sideW = side ? Math.max(side.w, HEAD_MIN_W) : 0;   // 좁은 기둥도 머리 폭만큼 — 머리가 칸 밖(고정 그림 · 종이 끝)으로 뻗지 않게
  const a = below ? lay(W, H - (P.HEAD + below.h + P.GAP)) : null, b = side ? lay(W - sideW - P.GAP, H) : null;
  const useSide = !!b && (!a || b.t > a.t * 1.001), sh = useSide ? b : a;
  if (!sh) { return false; }
  if (useSide) { mark(W - sideW - P.GAP, H); } else { mark(W, H - (P.HEAD + below.h + P.GAP)); }
  addPics(res, sh.placed, x, y);
  sh.slots.forEach(function (s) { addSlot(res, s.key, x + s.x, y + s.y, s.w, s.h); });
  if (useSide) {
    const sx = x + W - sideW;
    addSlot(res, 'unsorted', sx, y, side.w, P.HEAD + side.h);
    addPics(res, side.placed, sx, y + P.HEAD);
  } else {
    const top = y + H - (P.HEAD + below.h);
    addSlot(res, 'unsorted', x, top, below.w, P.HEAD + below.h);
    addPics(res, below.placed, x, top + P.HEAD);
  }
  return true;
}

/** 띠 · 기둥에 남는 칸인가 — 그림이 있고 큰 그림 칸 빈자리로 옮기지 않은 칸(mv — v2-fill.js). */
function inBand(inp, mv) { return function (k) { return inp[k].length > 0 && !(mv && mv.indexOf(k) >= 0); }; }

function fillIn(res, inp, mv, room, same, big) { return !(mv && mv.length) || window.FomsV2Fill.place(res, inp, mv, room, same, big.groups); }

/** 위 띠형 — 띠 높이 Hb. 띠 칸(자재 · 상세 · 평면 · 사진)은 머리 최소 폭만큼은 자리를 잡는다. wrap = 상세를 두 줄로 접는다(여백 줄이기). */
function band(inp, o, Hb, wrap, mv) {
  const P = pk(), A = inp.area, W = A.x1 - A.x0, HEAD = P.HEAD, GAP = P.GAP, cw = P.corner(inp, A);   // cw = 발주 리스트 칸 몫(띠가 그 앞에서 끝난다)
  const res = newRes('band'), same = o.sameScale !== false, big = bigGroups(inp), on = inBand(inp, mv);
  const hasBom = inp.bom.length > 0, hasNotes = inp.notes.length > 0;
  const colW = hasBom ? Math.max(bomBlock(inp.bom).w, HEAD_MIN_W, hasNotes ? NOTE_MIN_W : 0) : (hasNotes ? NOTE_MIN_W + 40 : 0);
  const nH = hasNotes ? HEAD + noteFlow(inp.notes, colW).h : 0;
  const colH = (hasBom ? HEAD + bomBlock(inp.bom).h : 0) + (hasNotes ? (hasBom ? GAP : 0) + nH : 0);
  const st = stampBox(inp.stamp);
  const smalls = big.smallKeys.concat(['photo']).filter(on);
  const anyBand = colW > 0 || smalls.length > 0;
  if (!anyBand) { Hb = 0; }
  if (anyBand && (colH > Hb || (st && st.h > Hb) || Hb - HEAD < 40)) { return null; }
  const cH = Hb - HEAD;
  const avail = W - cw - (colW ? colW + GAP : 0) - (st ? st.w + GAP : 0) - GAP * Math.max(0, smalls.length - 1);
  function cell(key, h) { return wrap && key === 'detail' ? P.stack(P.rows(inp.detail, 2, same), Infinity, h, same) : P.row(inp[key], Infinity, h, same); }
  function widths(k) {
    return smalls.map(function (key) { const r = cell(key, cH * k); return r ? Math.max(r.w, HEAD_MIN_W) : Infinity; });
  }
  let k = 1;
  if (smalls.length && sum(widths(1)) > avail) {
    let lo = 0, hi = 1;
    for (let i = 0; i < 24; i++) { const mid = (lo + hi) / 2; if (sum(widths(mid)) <= avail) { lo = mid; } else { hi = mid; } }
    k = lo;
    if (!(k > 0.05)) { return null; }
  }
  const order = o.photoFirst === false ? ['col'].concat(big.smallKeys, ['photo']) : ['photo', 'col'].concat(big.smallKeys);
  let x = A.x0;
  order.forEach(function (key) {
    if (key === 'col') {
      if (!colW) { return; }
      const b = putBom(res, inp, x, A.y0);
      putNotes(res, inp, x, A.y0 + (b.h ? b.h + GAP : 0), colW);
      x += colW + GAP;
      return;
    }
    if (!on(key)) { return; }
    const r = cell(key, cH * k);
    addSlot(res, key, x, A.y0, r.w, HEAD + r.h);
    addPics(res, r.placed, x, A.y0 + HEAD);
    x += Math.max(r.w, HEAD_MIN_W) + GAP;
  });
  if (st) { if (cw && x - GAP > A.x1 - cw - st.w) { return null; } putStamp(res, st, A.x1 - cw - st.w, A.y0); }   // 발주 리스트 칸 앞 강조가 띠와 겹치면 못 놓음
  const y = A.y0 + (anyBand ? Hb + GAP : 0), room = P.room(A.x0, y, W, A.y1 - y, inp.obstacles, big.groups, same);
  return putBig(res, inp, big, room.x, room.y, room.w, room.h, same) && fillIn(res, inp, mv, { x: A.x0, y: A.y0, w: W, h: A.y1 - A.y0 }, same, big) ? res : null;
}

/** 왼쪽 기둥형 — 기둥 폭 Wc. */
function column(inp, o, Wc, mv) {
  const P = pk(), A = inp.area, H = A.y1 - A.y0, HEAD = P.HEAD, GAP = P.GAP, cw = P.corner(inp, A);
  const res = newRes('column'), same = o.sameScale !== false, big = bigGroups(inp);
  const leftKeys = (o.photoFirst === false ? big.smallKeys.concat(['photo']) : ['photo'].concat(big.smallKeys)).filter(inBand(inp, mv));
  if (!leftKeys.length) { return null; }   // 기둥에 넣을 것이 없으면 위 띠형과 같다
  const rx = A.x0 + Wc + GAP, RW = A.x1 - rx;
  // 왼쪽 기둥: 사진은 기둥 폭 · 높이 40% 안, 나머지(상세 · 평면)는 남은 높이에 한 배율로
  let y = A.y0;
  const photoAt = leftKeys.indexOf('photo'), rest = leftKeys.filter(function (k) { return k !== 'photo'; });
  let ph = null;
  if (photoAt >= 0) {
    ph = P.stack(inp.photo, Wc, (rest.length ? 0.4 * H : H) - HEAD, same);
    if (!ph) { return null; }
  }
  const restH = H - (ph ? ph.h + HEAD + GAP : 0);
  const sh = rest.length ? P.shelves(rest.map(function (k) {
    return { key: k, units: inp[k].map(function (it) { return { members: [it] }; }) };
  }), Wc, restH, same) : { placed: [], slots: [], h: 0 };
  if (!sh) { return null; }
  function putPhoto() {
    addSlot(res, 'photo', A.x0, y, ph.w, HEAD + ph.h);
    addPics(res, ph.placed, A.x0, y + HEAD);
    y += HEAD + ph.h + GAP;
  }
  if (ph && photoAt === 0) { putPhoto(); }
  addPics(res, sh.placed, A.x0, y);
  sh.slots.forEach(function (s) { addSlot(res, s.key, A.x0 + s.x, y + s.y, s.w, s.h); });
  y += sh.h + (sh.h ? GAP : 0);
  if (ph && photoAt > 0) { putPhoto(); }
  // 오른쪽 위: 자재 · 특이 · 강조(특이는 자재 머리 최소 폭 뒤에서 — 머리끼리 겹치지 않게)
  const st = stampBox(inp.stamp), b = putBom(res, inp, rx, A.y0), bw = b.w ? Math.max(b.w, HEAD_MIN_W) + GAP : 0;
  let notesW = RW - cw - bw - (st ? st.w + GAP : 0), nh;
  if (inp.notes.length && notesW >= NOTE_MIN_W) {
    nh = putNotes(res, inp, rx + bw, A.y0, notesW).h;
  } else {
    nh = putNotes(res, inp, rx, A.y0 + (b.h ? b.h + GAP : 0), Math.max(b.w, NOTE_MIN_W)).h;
    nh = nh ? nh + (b.h ? b.h + GAP : 0) : 0;
  }
  if (st) { if (cw && bw + st.w > RW - cw) { return null; } putStamp(res, st, A.x1 - cw - st.w, A.y0); }   // 발주 리스트 칸 앞 강조가 자재와 겹치면 못 놓음
  const topH = Math.max(b.h, nh, st ? st.h : 0);
  const by = A.y0 + (topH ? topH + GAP : 0), room = P.room(rx, by, RW, A.y1 - by, inp.obstacles, big.groups, same);
  return putBig(res, inp, big, room.x, room.y, room.w, room.h, same) && fillIn(res, inp, mv, cw ? { x: rx, y: by, w: RW, h: A.y1 - by } : room, same, big) ? res : null;
}

function score(res, inp, o) {
  const base = inp.base || {}, byId = inp.byId, hasBase = Object.keys(base).length > 0;
  let minPct = Infinity, minId = null, mainPct = Infinity, minText = Infinity, pct = {};
  res.moves.forEach(function (m) {
    const it = byId[m.id];
    if (!it || !(it.nh > 0)) { return; }
    const b = base[m.id], p = hasBase ? (b && b.h > 0 ? m.h / b.h : null) : m.h / it.nh;
    if (p != null) { pct[m.id] = p; }
    if (it.slot === 'photo' || it.slot === 'unsorted') { return; }   // 사진 · 종류를 고르기 전 그림은 '가장 작은 그림'에서 뺀다
    if (p != null && p < minPct) { minPct = p; minId = m.id; }
    if (p != null && (it.slot === 'main' || it.slot === 'iso') && (!res.hero || res.hero.indexOf(m.id) >= 0)) { mainPct = Math.min(mainPct, p); }
    if (it.tx > 0) { minText = Math.min(minText, it.tx * m.h / it.nh); }
  });
  const lim = o.minText > 0 ? o.minText : MIN_TEXT, mp = minPct === Infinity ? 1 : minPct;
  res.pct = pct;
  res.pctBase = hasBase ? 'v1' : 'natural';
  res.minPct = minPct === Infinity ? null : minPct;
  res.minId = minId;
  res.mainPct = mainPct === Infinity ? null : mainPct;
  res.minText = minText === Infinity ? null : Math.round(minText * 10) / 10;
  res.score = mp + 0.5 * (mainPct === Infinity ? mp : mainPct) - (minText < lim ? 2 + (lim - minText) : 0) -
    (o.raw || !window.FomsV2Fill ? 0 : window.FomsV2Fill.penalty(res, inp));   // 빈자리 벌점(v2-fill) — 주 그림 크게가 다시 놓을 틀(raw)은 빼고
  res.crowded = (hasBase && minPct !== Infinity && minPct < CROWD_PCT) || minText < lim;
  return res;
}

function best(list, inp, o, tie) {   // tie = 같은 점수면 더 큰 쪽(그림 넓이 합 — 여백 줄이기)
  let top = null;
  list.forEach(function (r) {
    if (!r) { return; }
    score(r, inp, o);
    if (!top || r.score > top.score + 1e-9 || (tie && r.score > top.score - 1e-9 && tie(r) > tie(top) + 1)) { top = r; }
  });
  return top;
}

function compute(input, opts) {
  const o = opts || {}, inp = {};
  ['photo', 'detail', 'plan', 'unsorted', 'units', 'bom', 'notes'].forEach(function (k) { inp[k] = (input && input[k]) || []; });
  inp.stamp = (input && input.stamp) || null;
  inp.base = (input && input.base) || {};
  inp.area = inp.full = (input && input.area) || AREA;
  inp.byId = {};
  function mark(list, slot) { list.forEach(function (it) { inp.byId[it.id] = { nw: it.nw, nh: it.nh, tx: it.tx || 0, slot: slot }; }); }
  ['photo', 'detail', 'plan', 'unsorted'].forEach(function (k) { mark(inp[k], k); });
  inp.units.forEach(function (u) { mark(u.members, u.slot); });
  let obs = (input && input.obstacles) || [], full = inp.area, bands = [], fills = [], cols = [], bandF = [], colF = [], v, bv, fold = inp.detail.length > 1;
  const mvs = window.FomsV2Fill && inp.units.length ? window.FomsV2Fill.subsets(['detail', 'plan'].filter(function (k) { return inp[k].length; })).slice(1) : [];
  inp.obstacles = obs;
  function keep(list, r) { list.push(r && obs.length && pk().hits(r, obs) ? null : r); }   // 장애물에 닿는 틀은 버린다(잴 칸은 v2-pack areas)
  pk().areas(full, obs).forEach(function (ar) {
    const H = ar.y1 - ar.y0, W = ar.x1 - ar.x0;
    inp.area = ar;
    for (v = 64; v <= 0.55 * H; v += 8) { bv = band(inp, o, v); keep(bands, bv); keep(fills, bv); if (fold) { keep(fills, band(inp, o, v, true)); } }
    keep(bands, band(inp, o, 0));
    for (v = 160; v <= 0.45 * W; v += 12) { keep(cols, column(inp, o, v)); }
    mvs.forEach(function (mv) {   // 빈자리 채우기(v2-fill.js) — 평면 · 상세를 큰 그림 칸 빈자리로 옮겨 본 틀(눈금은 두 배 성기게)
      for (v = 64; v <= 0.55 * H; v += 16) { keep(bandF, band(inp, o, v, false, mv)); if (fold && mv.indexOf('detail') < 0) { keep(bandF, band(inp, o, v, true, mv)); } }
      for (v = 160; v <= 0.45 * W; v += 24) { keep(colF, column(inp, o, v, mv)); }
    });
  });
  inp.area = full;
  const H = window.FomsV2Hero, kit = { groups: bigGroups(inp).groups, score: function (r) { return score(r, inp, o); },
    cands: { band: fills.concat(bandF), column: cols.concat(colF) } };   // 주 그림 크게가 견줄 틀(v2-hero heroPick — 점수는 아래 best 가 매긴다)
  function fill(r) { return r.moves.reduce(function (a, m) { return a + (inp.byId[m.id] ? m.w * m.h : 0); }, 0); }
  // 고르게 쪽 틀(wb · cw): 빈자리 벌점 점수로, 같으면 그림 넓이 합이 큰 틀. 주 그림 크게의 바탕 틀(bb · cb)은 예전 점수. 추천은 고르게 쪽 점수.
  const raw = Object.assign({}, o, { raw: true }), bb = best(bands, inp, raw), cb = best(cols, inp, raw);
  const wb = best(fills.concat(bandF), inp, o, fill), cw = best(cols.concat(colF), inp, o, fill), pre = { b: wb ? wb.score : null, c: cw ? cw.score : null };
  const out = H ? { band: H.choose(bb, wb, inp, o, kit), column: H.choose(cb, cw, inp, o, kit) } : { band: bb, column: cb };
  out.rec = bb && cb ? (pre.c > pre.b + 0.005 ? 'column' : 'band') : (out.band ? 'band' : (out.column ? 'column' : ''));
  const pref = o.prefer === 'column' || o.prefer === 'band' ? o.prefer : '';
  out.best = pref && out[pref] ? pref : out.rec;
  return out;
}

export {};

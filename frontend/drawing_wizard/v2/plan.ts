// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 새 틀 — v2-plan. */

function S() { return window.FomsV2Slots; }

function bySlot(list) { return list || []; }

/** 틀 계산(v2-layout compute) — 배치 입력이 같으면 지난 결과를 그대로 쓴다. 빈자리 채우기로 한 번에 0.1초 넘게 걸리는데
    화면은 고르기 · 확대 · 저장 상태마다 다시 그린다(결과는 읽기만 한다 — apply · 화면 모두). */
let memo = { key: null, out: null };
const ORDER_BOX = { x: 1064, y: 40, w: 376, h: 200, corner: true }; // 발주 리스트 칸(#dws-orderbox 1074,40 366×190) + 여백 10 — 켜면 장애물(v2-pack corner)

function layout(input, opts) {
  const key = JSON.stringify([input, opts]);
  if (key !== memo.key) { memo = { key: key, out: window.FomsV2Layout.compute(input, opts) }; }
  return memo.out;
}

function settingsOf(ctx) {
  const s = (ctx && ctx.settings) || {};
  return { lowToUnsorted: s.lowToUnsorted !== false, photoFirst: s.photoFirst !== false,
    sameScale: s.sameScale !== false, lockMoved: s.lockMoved !== false };
}

/** 시트 → { g, kind, kindAuto, kitchen, letters, input, out, base, settings, laid, template, pick } */
function build(sheet, ctx) {
  const form = (sheet && sheet.form) || {}, set = settingsOf(ctx);
  const kindAuto = S().detectKind(ctx && ctx.productText);
  const kind = form.v2_kind || kindAuto, kitchen = kind === 'kitchen';
  const g = S().group((sheet && sheet.objects) || [], { lowToUnsorted: set.lowToUnsorted, lockMoved: set.lockMoved, kitchen: kitchen,
    guess: S().parseGuess(form.v2_ai), pins: S().parsePins(form.v2_pin) });
  const imgs = [].concat(g.photo, g.main, g.iso, g.detail, g.plan, g.unsorted);
  const items = imgs.length && ctx.items ? ctx.items(imgs) : [], byId = {};
  items.forEach(function (it) { byId[it.id] = it; });
  function item(o) { const it = byId[o.id] || {}; return { id: o.id, nw: it.nw || o.w, nh: it.nh || o.h, tx: it.tx || 0, order: it.order || 0 }; }
  function movable(list) { return bySlot(list).filter(function (o) { return !g.fixed[o.id]; }); }
  const pairIn = movable(g.main.concat(g.iso, g.detail)).map(function (o) {
    const it = item(o);
    it.label = g.lay[o.id];   // 짐작 칸 그림은 짐작 이름표로 짝을 찾는다(미분류로 두면 '그 밖' 묶음이 된다)
    return it;
  });
  const grp = window.FomsPartLayout && pairIn.length ? window.FomsPartLayout.groups(pairIn) : { units: [], small: [] };
  const units = grp.units.map(function (u) {
    return { slot: kitchen && u.kind === 'iso' ? 'iso' : 'main',
      members: u.members.map(function (m) { return { id: m.id, nw: m.nw, nh: m.nh, tx: m.tx }; }) };
  });
  const promoted = {};
  grp.units.forEach(function (u) { u.members.forEach(function (m) { promoted[m.id] = true; }); });
  function strip(list) { return list.map(function (o) { const it = item(o); return { id: it.id, nw: it.nw, nh: it.nh, tx: it.tx }; }); }
  function box(o) { const b = S().textBox(o); return { id: o.id, w: b.w, h: b.h }; }
  const stay = staying(g, imgs);
  const input = {
    photo: strip(movable(g.photo)),
    detail: strip(movable(g.detail).filter(function (o) { return !promoted[o.id]; })),
    plan: strip(movable(g.plan)),
    unsorted: strip(movable(g.unsorted)),
    units: units,
    bom: g.bom.filter(function (o) { return !g.stay[o.id]; }).map(box),
    notes: g.notes.filter(function (o) { return !g.stay[o.id]; }).map(box),
    stamp: g.stamp && !g.stay[g.stamp.id] ? box(g.stamp) : null,
    base: imgs.length && ctx.baseline ? ctx.baseline(imgs) : {},
    obstacles: imgs.filter(function (o) { return g.fixed[o.id]; }).map(stayBox)
      .concat(g.bom.concat(g.notes, g.stamp ? [g.stamp] : []).filter(function (o) { return g.stay[o.id]; }).map(stayBox))
      .concat(stay.map(stayBox))
      .concat(form.order_list_on === '1' ? [ORDER_BOX] : [])
  };
  const pick = form.v2_pick === 'band' || form.v2_pick === 'column' ? form.v2_pick : '';
  const style = form.v2_style === 'even' ? 'even' : 'hero';
  const out = layout(input, { sameScale: set.sameScale, photoFirst: set.photoFirst, hero: style === 'hero',
    heroSize: parseInt(form.v2_hero_size, 10) || 0, prefer: pick });
  const laid = form.v2_layout === 'band' || form.v2_layout === 'column';
  // 칸 글자 = 정리한 시트는 종이 위 읽는 순서(v2-slots letters) — 종이 머리 · 왼쪽 카드가 같은 plan 에서 읽는다(그리는 순서와 무관)
  return { g: g, kind: kind, kindAuto: kindAuto, kitchen: kitchen, letters: S().letters(g, kitchen, laid), input: input,
    out: out, base: input.base, settings: set, laid: laid,
    template: form.v2_layout || '', pick: pick, style: style, items: byId, stay: stay.length };
}

/** 다시 배치해도 그 자리에 남는 그림 밖 글자 · 도형 · 펜(g.free) 중 종이 칸에 걸친 것 — 잠긴 것, 그리고 apply '그림 따라가기'가
    데려가지 않는 것(가운데가 배치 자리(part.arr)에 그대로 있는 그림 안이 아닌 것). 칸 밖(아래 띠 · 여백)은 상관없어 뺀다. */
function staying(g, imgs) {
  const A = window.FomsV2Layout.AREA;
  const hosts = imgs.filter(function (o) { return !g.fixed[o.id] && !o.locked && o.part && o.part.arr && !S().moved(o); });
  return (g.free || []).filter(function (o) {
    const b = stayBox(o), cx = b.x + b.w / 2, cy = b.y + b.h / 2;
    if (!(b.x < A.x1 && A.x0 < b.x + b.w && b.y < A.y1 && A.y0 < b.y + b.h)) { return false; }
    return !(!o.locked && S().role(o) === 'free' && hosts.some(function (h) { return inside(cx, cy, h); }));   // apply 와 같은 판정
  });
}

/** 지금 자리 기준 % — { id: 비율 } (기준이 없으면 원본 대비). 사진도 넣는다(화면이 뺀다). */
function nowPct(plan, sheet) {
  const out = {}, base = plan.base || {}, hasBase = Object.keys(base).length > 0;
  ((sheet && sheet.objects) || []).forEach(function (o) {
    if (o.type !== 'image') { return; }
    const b = base[o.id], it = plan.items[o.id];
    if (hasBase) { if (b && b.h > 0) { out[o.id] = o.h / b.h; } }
    else if (it && it.nh > 0) { out[o.id] = o.h / it.nh; }
  });
  return out;
}

/** 객체 상자(스테이지 좌표) — 글자 = textBox, 펜 · 선 = 점들, 그림 · 네모 = (x, y)를 축으로 돌린 모양을 감싼 상자(Konva offset 0). */
function stayBox(o) {
  if (o.type === 'text') { return S().textBox(o); }
  let xs = [], ys = [], i;
  if (o.points && o.points.length >= 2) {
    for (i = 0; i + 1 < o.points.length; i += 2) { xs.push(o.points[i]); ys.push(o.points[i + 1]); }
  } else {
    const r = (o.type === 'ellipse' ? 0 : (o.rotation || 0)) * Math.PI / 180, c = Math.cos(r), s = Math.sin(r), w = o.w || 0, h = o.h || 0;
    xs = [0, w * c, -h * s, w * c - h * s].map(function (v) { return (o.x || 0) + v; });
    ys = [0, w * s, h * c, w * s + h * c].map(function (v) { return (o.y || 0) + v; });
  }
  const x0 = Math.min.apply(null, xs), y0 = Math.min.apply(null, ys);
  return { x: x0, y: y0, w: Math.max.apply(null, xs) - x0, h: Math.max.apply(null, ys) - y0 };
}

function inside(px, py, r) { return px >= r.x && px <= r.x + r.w && py >= r.y && py <= r.y + r.h; }

function freeCenter(o) { const b = stayBox(o); return { x: b.x + b.w / 2, y: b.y + b.h / 2 }; }

function follow(o, from, to) {
  const sx = from.w > 0 ? to.w / from.w : 1, sy = from.h > 0 ? to.h / from.h : 1;
  function X(v) { return Math.round(to.x + (v - from.x) * sx); }
  function Y(v) { return Math.round(to.y + (v - from.y) * sy); }
  if (o.points && o.points.length) {
    o.points = o.points.map(function (v, i) { return i % 2 ? Y(v) : X(v); });
    return;
  }
  o.x = X(o.x || 0);
  o.y = Y(o.y || 0);
  if ((o.type === 'rect' || o.type === 'ellipse') && o.w > 0 && o.h > 0) {
    o.w = Math.max(1, Math.round(o.w * sx));
    o.h = Math.max(1, Math.round(o.h * sy));
  }
}

/** 고른 틀(res)을 시트에 붙인다. opts.template = 'band'|'column'. 돌려주는 값 = 옮긴 객체 수. */
function apply(sheet, res, opts) {
  if (!sheet || !res) { return 0; }
  let byId = {}, carriers = [], n = 0;
  (sheet.objects || []).forEach(function (o) { byId[o.id] = o; });
  res.moves.forEach(function (m) {
    const o = byId[m.id];
    if (o && o.type === 'image' && o.part && o.part.arr && !S().moved(o) && !o.locked) {
      carriers.push({ from: { x: o.x, y: o.y, w: o.w, h: o.h }, to: m });
    }
  });
  if (carriers.length) {
    (sheet.objects || []).forEach(function (o) {
      if (o.locked || S().role(o) !== 'free') { return; }
      let c = freeCenter(o), host = null;
      carriers.forEach(function (k) {
        if (inside(c.x, c.y, k.from) && (!host || k.from.w * k.from.h < host.from.w * host.from.h)) { host = k; }
      });
      if (host) { follow(o, host.from, host.to); n += 1; }
    });
  }
  res.moves.forEach(function (m) {
    const o = byId[m.id];
    if (!o) { return; }
    o.x = m.x;
    o.y = m.y;
    if (o.type === 'image') {
      o.w = m.w;
      o.h = m.h;
      if (o.part) { o.part.arr = [m.x, m.y, m.w, m.h]; }
    }
    n += 1;
  });
  sheet.form = sheet.form || {};
  sheet.form.v2_layout = (opts && opts.template) || res.template;
  return n;
}

/** 틀(res)을 붙이면 바뀌는 것 — { n: 자리 · 크기가 바뀌는 그림 수, any: 무엇이든 바뀌나(놓인 틀 이름 포함) }. */
function diff(sheet, res, template) {
  let byId = {}, n = 0, any = ((sheet && sheet.form) || {}).v2_layout !== (template || (res && res.template));
  ((sheet && sheet.objects) || []).forEach(function (o) { byId[o.id] = o; });
  ((res && res.moves) || []).forEach(function (m) {
    const o = byId[m.id], img = !!o && o.type === 'image';
    if (!o || (o.x === m.x && o.y === m.y && (!img || (o.w === m.w && o.h === m.h)))) { return; }
    any = true;
    if (img) { n += 1; }
  });
  return { n: n, any: any };
}

/** 지금 틀로 다시 놓으면 가장 작은 그림 % — 고정 그림은 지금 크기 그대로 친다(사진 · 기타 그림은 뺀다). pct = nowPct 결과. */
function afterPct(plan, pct) {
  let g = plan && plan.g, res = plan && plan.out[plan.out.best], low = res ? res.minPct : null;
  if (!res) { return null; }
  Object.keys(g.fixed).forEach(function (id) {
    const p = (pct || {})[id], skip = g.labels[id] === '사진' || g.unsorted.some(function (o) { return o.id === id; });
    if (p > 0 && !skip && (low == null || p < low)) { low = p; }
  });
  return low;
}

/** 시트 2장으로 나눌 그림 묶음 — 큰 그림 짝 · 상세 · 평면을 원본 넓이로 반씩(짝은 가르지 않는다).
    [새 시트로 옮길 id 배열] 하나를 돌려준다(못 나누면 null). 사진 · 자재표 · 특이 사항은 이 시트에 남는다. */
function splitGroups(plan) {
  const inp = plan && plan.input;
  if (!inp) { return null; }
  const blocks = inp.units.map(function (u) {
    return { ids: u.members.map(function (m) { return m.id; }), area: u.members.reduce(function (s, m) { return s + m.nw * m.nh; }, 0) };
  }).concat(inp.detail.concat(inp.plan).map(function (it) { return { ids: [it.id], area: it.nw * it.nh }; }));
  if (blocks.length < 2) { return null; }
  let total = blocks.reduce(function (s, b) { return s + b.area; }, 0), acc = 0, moved = [];
  blocks.forEach(function (b, i) {
    if (i === 0 || acc + b.area / 2 <= total / 2) { acc += b.area; return; }
    moved = moved.concat(b.ids);
  });
  return moved.length ? [moved] : null;
}

export {};

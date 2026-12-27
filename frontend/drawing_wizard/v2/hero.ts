// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 새 틀 — v2-hero. */

export const LEAD = 1.3;
export const RATIO = 0.5;
export const GAIN = 1.15;
export const RMIN = 0.2;
const PER = 5;
const DROP = 0.1;
const PHOTO_H = 200; // PHOTO_H = v2-fill 사진 벌점 기준과 같다

function pk() { return window.FomsV2Pack; }

function areaOf(u) { return u.members.reduce(function (s, m) { return s + m.nw * m.nh; }, 0); }

export function pack(groups, W, H, same, opts) {
  const o = opts || {}, P = pk(), GAP = P.GAP, HEAD = P.HEAD, list = (groups || []).filter(function (g) { return g.units && g.units.length; }), all = [];
  list.forEach(function (g) { g.units.forEach(function (u) { all.push({ g: g, u: u }); }); });
  if (all.length < 2) { return null; }
  const ranked = all.slice().sort(function (a, b) { return areaOf(b.u) - areaOf(a.u); }), hero = ranked[0];
  if (!o.free && areaOf(hero.u) < LEAD * areaOf(ranked[1].u)) { return null; }
  const single = list.length === 1;
  if (!single && hero.g.units.length > 1) { return null; }
  const rest = single ? [{ key: hero.g.key, units: hero.g.units.filter(function (u) { return u !== hero.u; }) }]
    : list.filter(function (g) { return g !== hero.g; });
  const minH = o.minH || {}, ratio = o.ratio > 0 ? o.ratio : RATIO, top = single ? HEAD : 0, heroHead = single ? 0 : HEAD, Hc = H - top;
  function fit(r, t) {
    return !!r && r.t >= ratio * t && r.placed.every(function (p) { return !(minH[p.id] > p.h); });
  }
  const ways = [
    function (t) {   // 주 그림 왼쪽 · 나머지 오른쪽
      const b = P.block(hero.u, t, same);
      if (heroHead + b.h > Hc || b.w + GAP >= W) { return null; }
      const r = P.shelves(rest, W - b.w - GAP, Hc, same, single, o.goal ? t : 0);
      return fit(r, t) ? { b: b, r: r, rx: b.w + GAP, ry: 0 } : null;
    },
    function (t) {   // 주 그림 위 · 나머지 아래
      const b = P.block(hero.u, t, same), hh = heroHead + b.h;
      if (b.w > W || hh + GAP >= Hc) { return null; }
      const r = P.shelves(rest, W, Hc - hh - GAP, same, single, o.goal ? t : 0);
      return fit(r, t) ? { b: b, r: r, rx: 0, ry: hh + GAP } : null;
    }
  ];
  let cap = P.tCap([hero.u], same), bestT = 0, pick = null;
  if (o.goal > 0) { cap = Math.min(cap, same ? o.goal / P.unitH(hero.u) : o.goal); }
  ways.forEach(function (way) {   // 막대 값에 둘 다 닿으면 나머지가 더 크게 나오는 쪽
    const t = P.search(cap, function (v) { return !!way(v); }), got = t > 0 ? way(t) : null;
    if (t > bestT || (o.goal && got && pick && t === bestT && got.r.t > pick.r.t)) { bestT = t; pick = got; }
  });
  if (!pick) { return null; }
  let out = [], b = pick.b, hy = top + heroHead, w = 0, h = 0;
  for (let k = 0, mx = 0; k < hero.u.members.length; mx += b.ws[k] + GAP, k++) {
    out.push({ id: hero.u.members[k].id, x: mx, y: hy + b.h - b.hs[k], w: b.ws[k], h: b.hs[k] });
  }
  pick.r.placed.forEach(function (p) { out.push({ id: p.id, x: p.x + pick.rx, y: p.y + top + pick.ry, w: p.w, h: p.h }); });
  out.forEach(function (p) { w = Math.max(w, p.x + p.w); h = Math.max(h, p.y + p.h); });
  const slots = single ? [{ key: hero.g.key, x: 0, y: 0, w: w, h: h }]
    : [{ key: hero.g.key, x: 0, y: 0, w: b.w, h: heroHead + b.h }].concat(pick.r.slots.map(function (s) {
      return { key: s.key, x: s.x + pick.rx, y: s.y + pick.ry, w: s.w, h: s.h };
    }));
  return { placed: out, slots: slots, w: w, h: h, t: bestT, hero: hero.u.members.map(function (m) { return m.id; }) };
}

/** 묶음 id 들 가운데 가장 큰 높이 — list = [{ id, h }] 또는 { id: { h } }. */
function tall(ids, list) {
  const arr = Array.isArray(list) ? list : Object.keys(list).map(function (k) { return list[k]; });
  return arr.reduce(function (h, p) { return ids.indexOf(p.id) >= 0 ? Math.max(h, p.h) : h; }, 0);
}

/** 빈자리를 채운 틀(v2-fill)에서 옮긴 칸(평면 · 상세)을 뺀 모습 — 주 그림을 키운 뒤 남은 빈자리에 다시 옮겨 넣는다. */
function strip(res, inp) {
  const gone = {}, keys = {};
  res.fillKeys.forEach(function (k) { keys[k] = true; (inp[k] || []).forEach(function (it) { gone[it.id] = true; }); });
  return Object.assign({}, res, { moves: res.moves.filter(function (m) { return !gone[m.id]; }),
    slots: res.slots.filter(function (s) { return !keys[s.key]; }) });
}

export function refine(res, inp, o, kit, ref) {
  const L = window.FomsV2Layout, B = res && res.big, base = inp.base || {}, hasBase = Object.keys(base).length > 0;
  if (!B) { return res; }
  const mv = res.fillKeys && res.fillKeys.length ? res.fillKeys : null, work = mv ? strip(res, inp) : res;
  let lim = o.minText > 0 ? o.minText : L.MIN_TEXT, ids = {}, cur = {}, minH = {}, keys = {}, gain = Infinity, same = o.sameScale !== false;
  kit.groups.forEach(function (g) {
    keys[g.key] = true;
    g.units.forEach(function (u) { u.members.forEach(function (m) { ids[m.id] = true; }); });
  });
  work.moves.forEach(function (m) { if (ids[m.id]) { cur[m.id] = m; } });
  Object.keys(cur).forEach(function (id) {
    let it = inp.byId[id], floor = 0;
    if (it && it.tx > 0 && it.nh > 0) { floor = lim * it.nh / it.tx; }
    if (hasBase && base[id] && base[id].h > 0) { floor = Math.max(floor, L.CROWD_PCT * base[id].h); }
    minH[id] = Math.min(floor, cur[id].h);
  });
  const top = o.quick ? null : pack(kit.groups, B.w, B.h, same, { ratio: RMIN, free: true });   // 막대 끝 — 숫자 기준 없이 가장 크게
  const even = top ? tall(top.hero, ref ? ref.moves : cur) || tall(top.hero, cur) : 0;   // 막대 100% = 고르게로 놓일 틀(ref — 빈자리 채우기)의 주 그림
  const max = even > 0 ? Math.floor(100 * tall(top.hero, top.placed) / even) : 0;
  const want = max > 100 && o.heroSize > 0 ? Math.min(max, Math.max(100, Math.round(o.heroSize))) : 0;
  res.size = max > 100 ? { min: 100, max: max, pct: 100, manual: want > 0 } : null;
  const bt = want ? pack(kit.groups, B.w, B.h, same, { ratio: RMIN, free: true, goal: even * want / 100 })
    : pack(kit.groups, B.w, B.h, same, { minH: minH });
  if (!bt) { return res; }
  bt.placed.forEach(function (p) { if (bt.hero.indexOf(p.id) >= 0 && cur[p.id]) { gain = Math.min(gain, p.h / cur[p.id].h); } });
  if (gain === Infinity || !(want || gain >= GAIN)) { return res; }   // 막대 값은 조금 커져도 따른다
  const grown = { hero: bt.hero, moves: work.moves.filter(function (m) { return !ids[m.id]; }).concat(bt.placed.map(function (p) {
    return { id: p.id, x: Math.round(B.x + p.x), y: Math.round(B.y + p.y), w: p.w, h: p.h };
  })), slots: work.slots.filter(function (s) { return !keys[s.key]; }).concat(bt.slots.map(function (s) {
    return { key: s.key, x: Math.round(B.x + s.x), y: Math.round(B.y + s.y), w: Math.round(s.w), h: Math.round(s.h) };
  })) };
  if (mv && !window.FomsV2Fill.place(grown, inp, mv, res.fillRoom || B, same, kit.groups)) { return res; }   // 옮긴 칸이 들어갈 빈자리가 없으면 안 키운다
  if (o.hero === false) {   // 고르게 — 키운 모습은 미리보기로만(숫자는 heroPick 이 틀을 견줄 때)
    const look = kit.score(Object.assign({}, res, grown));
    res.alt = { style: 'hero', slots: look.slots, mainPct: look.mainPct, minPct: look.minPct, minText: look.minText, score: look.score,
      photoH: photoOf(look, inp), smallMax: smallOf(look, inp) };
    return res;
  }
  res.alt = { style: 'even', slots: res.slots, mainPct: res.mainPct };
  const size = res.size && Object.assign({}, res.size, { pct: Math.round(100 * tall(bt.hero, bt.placed) / even) }), out = kit.score(Object.assign(res, grown));
  out.size = size;
  return out;
}

function photoOf(r, inp) {
  return r.moves.reduce(function (h, m) { const it = inp.byId[m.id]; return it && it.slot === 'photo' ? Math.min(h, m.h) : h; }, Infinity);
}

function smallOf(r, inp) {   // 상세 · 평면 가운데 가장 크게 놓인 % — 주 그림 % 보다 크면 비율이 이상하다
  return Object.keys(r.pct || {}).reduce(function (v, id) {
    const it = inp.byId[id];
    return it && (it.slot === 'detail' || it.slot === 'plan') ? Math.max(v, r.pct[id]) : v;
  }, 0);
}

/** 키운 모습 — 주 그림 크게면 결과 자체, 고르게면 미리보기(res.alt). */
function lookOf(r, inp) {
  if (r && r.hero) { r.photoH = photoOf(r, inp); r.smallMax = smallOf(r, inp); return r; }
  return r && r.alt && r.alt.style === 'hero' ? r.alt : null;
}

function dupe(r) { return Object.assign({}, r, { moves: r.moves.slice(), slots: r.slots.slice() }); }

function readable(x) { return !(x.minText != null && x.minText < window.FomsV2Layout.MIN_TEXT); }

/** 키운 모습 l 이 tl 보다 나은가 — 치수 글자 8px 를 지키는 쪽이 먼저(둘 다 못 지키면 더 읽히는 쪽). 그다음은 사진(PHOTO_H 까지) ·
    가장 작은 그림을 DROP 넘게 줄이지 않고 상세 · 평면을 주 그림보다 크게 놓지 않으면서 점수(빈자리 · 사진 벌점 포함)가 높은 쪽. */
function better(l, tl) {
  const okL = readable(l), okT = readable(tl), dMin = (l.minPct || 0) - (tl.minPct || 0);
  if (okL !== okT) { return okL; }
  if (!okL) { return l.minText > tl.minText + 0.5 && dMin >= -0.02; }
  if (l.photoH < Math.min(tl.photoH, PHOTO_H) - 2 || dMin < -DROP) { return false; }
  if (l.smallMax > Math.max(l.mainPct, tl.smallMax) + 0.01) { return false; }
  return l.score > tl.score + 0.02;
}

/** 고른 틀(plain)과 옮긴 칸 묶음마다 점수 높은 틀 PER 개에서 키워 보고 나은 모습(better). 고른 틀에서 못 키우거나 막대로 정했으면
    그대로. 키운 모습이 치수 글자 8px 를 못 지키는데 고르게는 지키면 안 키운다(막대 범위는 남긴다). 고르게 스타일은 틀을 그대로 두고
    미리보기 · 막대만 이긴 틀에서 — 두 스타일이 같은 모습을 본다. */
function heroPick(plain, inp, o, kit, ref) {
  let top = refine(dupe(plain), inp, o, kit, ref), tl = lookOf(top, inp), win = plain, q = Object.assign({}, o, { quick: true }), seen = {};
  if (!tl || o.heroSize > 0) { return top; }
  ((kit.cands || {})[plain.template] || []).filter(Boolean).sort(function (a, b) { return b.score - a.score; }).forEach(function (c) {
    const k = (c.fillKeys || []).join('+');   // 묶음마다 PER 개 — 평면을 옮긴 틀만 몰려 상세를 옮긴 틀을 못 봤다
    seen[k] = (seen[k] || 0) + 1;
    if (c === plain || seen[k] > PER) { return; }
    const l = lookOf(refine(dupe(c), inp, q, kit, ref), inp);
    if (l && better(l, tl)) { win = c; tl = l; }
  });
  if (win !== plain) { top = refine(dupe(win), inp, o, kit, ref); }   // 이긴 틀만 막대 범위까지 다시
  const keep = !readable(tl) && readable(ref || plain);
  if (!keep && (o.hero !== false || win === plain)) { return top; }
  const r = dupe(plain);
  r.alt = keep ? null : top.alt;
  r.size = top.size;
  return r;
}

/** 틀 고르기 끝(v2-layout compute): 주 그림을 키우면 원래 틀(plain), 안 키우는 시트(고르게 · 두드러진 그림 없음)는 여백을 덜 남기는 틀(filled —
    상세 두 줄 · 빈자리 채우기 v2-fill). 미리보기(alt)는 두 스타일이 실제로 놓일 모습, 막대(size) 100% 는 고르게로 놓일 주 그림 높이. */
export function choose(plain, filled, inp, o, kit) {
  const ref = filled && filled !== plain ? filled : null, r = plain ? heroPick(plain, inp, o, kit, ref) : null;
  if (r && r.hero && ref) { r.alt = { style: 'even', slots: ref.slots, mainPct: ref.mainPct }; }
  if (r && (r.hero || !filled || filled === plain)) { return r; }
  const f = filled ? (filled.fillKeys ? filled : refine(filled, inp, o, kit)) : null;   // 빈자리 채운 틀은 heroPick 이 이미 견줬다
  if (!f || !r) { return f || r; }
  if (f.hero) { return r; }
  f.alt = r.alt;
  f.size = r.size;
  return f;
}

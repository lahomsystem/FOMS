// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 그림 조각 — part-layout. */

const GAP = 16;
const MAX_UP = 1.25;
export const MIN_TEXT = 8;
const FALLBACK_H = 150; // 글자 크기를 하나도 모를 때만: 큰 그림 줄이 이보다 낮으면 '너무 작음'
const GOOD_TEXT = 9.5; // 남은 칸 그림은 먼저 치수 글자가 이만큼 되게 놓아 본다(실화면 V3: 평면·입체가 8.2px 까지 내려갔다)
export const PHOTO_MIN = 120; // 현장 사진 높이 하한(실화면 V3: 그림 15장 시트에서 63×84 우표만 해졌다)
const STEPS = 8; // 줄에 다 들어가는 가장 큰 배율에서 0.93배씩 줄여 보는 횟수
const MAX_TRY = 22; // 한 후보 틀에서 재 보는 배율 수 상한
const WIDTHS = [1, 0.72, 0.55]; // 큰 그림 줄을 칸 폭의 이만큼까지만 — 좁히면 줄이 늘고 오른쪽에 평면·입체 자리가 생긴다
const SHRINK = [1, 0.8, 0.64, 0.5]; // 남은 칸 그림이 다 안 들어가면 그 그림들만 이만큼 줄여 다시 놓아 본다
const FRONT = { '정면·내부': 1, '정면·도어': 1, '사이드뷰': 1 }; // 사이드뷰(2026-10-28)는 정면 줄에
const ISO = { '입체·내부': 1, '입체·도어': 1 };
const RATIOS = {          // 큰 그림 줄 높이에 대한 비율(큰 것부터). tight = 글자를 못 지킬 때만 더 줄여 보는 값
  iso: [1, 0.9, 0.8, 0.7, 0.6, 0.5], plan: [1.25, 1.1, 1, 0.9, 0.8, 0.7, 0.6, 0.5], small: [0.6, 0.55, 0.5, 0.45, 0.4, 0.35],
  photo: [0.7, 0.6, 0.5, 0.45, 0.4, 0.35], tight: [0.3, 0.25, 0.2, 0.15, 0.1, 0.07]
};
const MODE = { iso: 'fit', plan: 'fit', small: 'top', photo: 'left', unit: 'fit' };

function sameSize(a, b) {
  return Math.abs(a.nw - b.nw) <= 0.02 * Math.max(a.nw, b.nw) && Math.abs(a.nh - b.nh) <= 0.02 * Math.max(a.nh, b.nh);
}

function side(it) { return /내부$/.test(it.label) ? 0 : (/도어$/.test(it.label) ? 2 : 1); } // 내부 · 모름 · 도어

function flat(units) { return units.reduce(function (a, u) { return a.concat(u.members); }, []); }

function pad(r, p) { return { x: r.x - p, y: r.y - p, w: r.w + 2 * p, h: r.h + 2 * p }; }

function unitH(u) { return Math.max.apply(null, u.members.map(function (m) { return m.nh; })); }

function one(it) { return { kind: it.kind, members: [it], order: it.order }; }

/** 같은 크기 짝 묶기 — 올린 순서가 가장 가까운 것, 내부+내부·도어+도어는 짝이 아니다.
    부품·서랍으로 짐작했다가 짝으로 올린 그림(promoted)은 짝의 반대쪽 이름을 guess 에 적는다. */
function pairUp(main, guess) {
  const used = {}, units = [];
  main.forEach(function (m, i) {
    if (used[i]) { return; }
    used[i] = true;
    let best = -1;
    main.forEach(function (p, j) {
      if (used[j] || p.kind !== m.kind || !sameSize(p, m)) { return; }
      if (side(m) !== 1 && side(m) === side(p)) { return; }
      if (best < 0 || Math.abs(p.order - m.order) < Math.abs(main[best].order - m.order)) { best = j; }
    });
    let members = [m], b = main[best];
    if (b) {
      used[best] = true;
      members = side(b) < side(m) ? [b, m] : [m, b];
      [[m, b], [b, m]].forEach(function (q) {
        if (q[0].promoted && side(q[1]) !== 1) {
          guess[q[0].id] = (q[0].kind === 'front' ? '정면·' : '입체·') + (side(q[1]) === 0 ? '도어' : '내부');
        }
      });
    }
    units.push({ kind: m.kind, members: members, order: m.order });
  });
  const rank = { front: 0, iso: 1, other: 2 };
  return units.sort(function (a, b) { return (rank[a.kind] - rank[b.kind]) || (a.order - b.order); });
}

/** 종류별 무리: units(정면·입체·미분류 묶음) · plan · small(서랍·부품) · photo(사진·그림 아님) · guess. */
export function groups(items) {
  const list = (items || []).filter(function (it) { return it && it.nw > 0 && it.nh > 0; }).map(function (it, i) {
    return { id: it.id, nw: it.nw, nh: it.nh, label: String(it.label || '미분류'), seq: i,
      order: isFinite(it.order) ? it.order : i, tx: it.tx > 0 ? it.tx : 0 };
  }).sort(function (a, b) { return (a.order - b.order) || (a.seq - b.seq); });
  const known = list.filter(function (it) { return FRONT[it.label] || ISO[it.label]; });
  const frontH = known.filter(function (k) { return FRONT[k.label]; }).map(function (k) { return k.nh; });
  const g = { main: [], plan: [], small: [], photo: [], all: list, guess: {} };
  list.forEach(function (it) {
    const twin = known.filter(function (k) { return k !== it && sameSize(k, it); })[0];
    const small = it.label === '서랍 단면' || it.label === '부품 상세';
    if (FRONT[it.label] || ISO[it.label] || it.label === '미분류' || (small && twin)) {
      it.kind = FRONT[it.label] ? 'front' : (ISO[it.label] ? 'iso' : (twin ? (FRONT[twin.label] ? 'front' : 'iso') : 'other'));
      if (it.kind === 'other' && frontH.some(function (h) { return Math.abs(it.nh - h) <= 0.03 * h; })) { it.kind = 'front'; }
      it.promoted = small;
      g.main.push(it);
    } else if (it.label === '평면·상판' || it.label === '탑뷰') { it.kind = 'plan'; g.plan.push(it); }
    else if (small) { it.kind = 'small'; g.small.push(it); }
    else { it.kind = 'photo'; g.photo.push(it); }
  });
  g.photo.sort(function (a, b) { return ((a.label === '그림 아님') - (b.label === '그림 아님')) || (a.order - b.order) || (a.seq - b.seq); });
  g.units = pairUp(g.main, g.guess);
  return g;
}

/** 모두 줄에 둘 때도 종류를 모르는 그림 중 키가 유난히 다른 것(예: 이름이 늦은 휴대폰 사진)은 남은 칸으로 —
    같은 배율로 줄에 넣으면 그 한 장 때문에 모듈 그림이 다 작아진다. */
function coreRows(units) {
  const hs = units.map(unitH).sort(function (a, b) { return a - b; });
  const med = hs.length ? hs[(hs.length - 1) >> 1] : 0, rows = [], out = [];
  units.forEach(function (u) {
    const h = unitH(u);
    (u.kind !== 'other' || (h >= 0.6 * med && h <= 1.6 * med) ? rows : out).push(u);
  });
  return { rows: rows, extra: out };
}

function context(P, g, area, obstacles, reserve, minText, probe) {
  const blocks = (obstacles || []).slice();
  if (reserve) { blocks.push(reserve); }
  const front = g.units.filter(function (u) { return u.kind === 'front'; });
  const rest = g.units.filter(function (u) { return u.kind !== 'front'; });
  const variants = [coreRows(g.units)];
  if (front.length && rest.length) { variants.unshift({ rows: front, extra: rest }); }   // 입체·미분류 묶음은 남은 칸에
  const starts = [area.y0];
  if (reserve && reserve.y + reserve.h + GAP < area.y1 && reserve.y + reserve.h + GAP > area.y0) { starts.push(reserve.y + reserve.h + GAP); }
  let usable = (area.x1 - area.x0) * (area.y1 - area.y0), tallest = 1, good = Math.max(GOOD_TEXT, minText + 1.5);
  if (reserve) {   // 채운 넓이는 자재표 자리를 뺀 넓이에 견준다
    usable -= Math.max(0, Math.min(area.x1, reserve.x + reserve.w) - Math.max(area.x0, reserve.x)) *
      Math.max(0, Math.min(area.y1, reserve.y + reserve.h) - Math.max(area.y0, reserve.y));
  }
  g.all.forEach(function (it) { tallest = Math.max(tallest, it.nh); });
  return { P: P, g: g, area: area, blocks: blocks, variants: variants, starts: starts, free0: P.freeRects(area, blocks, 0),
    minText: minText, usable: Math.max(1, usable), tallest: tallest, hasRows: g.units.length > 0, photoMin: PHOTO_MIN,
    good: good, floors: probe ? [0] : [good, 0],
    tail: g.plan.map(one).concat(g.small.map(one), g.photo.map(one)),
    hasText: g.all.some(function (it) { return it.tx > 0 && it.kind !== 'photo'; }) };
}

function textPx(it, scale) { return (it.tx > 0 && it.kind !== 'photo') ? it.tx * scale : Infinity; }

/** 묶음을 이 높이 밑으로는 줄이지 않는다 — 현장 사진은 photoMin, 글자가 있는 그림은 치수 글자가 px 가 되는 높이(확대 상한 안). */
function floorH(ctx, u, px) {
  const hN = unitH(u), need = Math.max.apply(null, u.members.map(function (m) {
    return m.label === '사진' ? ctx.photoMin : (px > 0 && m.tx > 0 && m.kind !== 'photo' ? px * hN / m.tx : 0); }));
  return Math.min(Math.ceil(need), Math.round(hN * MAX_UP));
}

/** 묶음 하나를 배율 sc 로 놓을 크기 — 짝은 옆으로 붙인다. */
function block(u, sc) {
  const ws = u.members.map(function (m) { return Math.max(1, Math.round(m.nw * sc)); });
  const hs = u.members.map(function (m) { return Math.max(1, Math.round(m.nh * sc)); });
  return { ws: ws, hs: hs, w: ws.reduce(function (a, b) { return a + b; }, 0) + GAP * (ws.length - 1), h: Math.max.apply(null, hs) };
}

/** 남은 빈 칸에 묶음을 차례로 넣는다. fixed 묶음은 줄 배율 s 그대로, 나머지는 줄 높이의 비율(× cap)로 큰 것부터 —
    strict 면 floorH(글자 floor px · 사진 하한) 밑으로는 줄이지 않는다. */
function fill(ctx, free, list, mainH, s, strict, cap, floor) {
  const areaW = ctx.area.x1 - ctx.area.x0, placed = [];
  for (let i = 0; i < list.length; i++) {
    const u = list[i].unit, grp = list[i].fixed ? 'unit' : (RATIOS[u.kind] ? u.kind : 'iso'), hN = unitH(u);
    const top = u.kind === 'other' ? Math.max(Math.round(hN * s), floorH(ctx, u, ctx.minText)) : Infinity;   // 모르면 줄 배율만큼(글자는 지킴)
    const lo = strict && !list[i].fixed ? Math.min(floorH(ctx, u, floor), top) : 0;
    const ratios = list[i].fixed ? [0] : (strict ? RATIOS[grp] : RATIOS[grp].concat(RATIOS.tight));
    let rect = null, bl = null, last = -1;
    for (let r = 0; r < ratios.length && !rect; r++) {
      var sc = s;
      if (!list[i].fixed) {
        const hh = Math.min(Math.round(mainH * ratios[r] * cap), Math.round(hN * MAX_UP), top);
        sc = Math.max(hh, lo) / hN;
      }
      bl = block(u, sc);
      if (bl.w > areaW) { sc *= (areaW - GAP * (bl.ws.length - 1)) / (bl.w - GAP * (bl.ws.length - 1)); bl = block(u, sc); }
      if (bl.h === last) { continue; }
      last = bl.h;
      if (strict && u.members.some(function (m) { return textPx(m, sc) < ctx.minText; })) { continue; }
      rect = ctx.P.pick(free, bl.w, bl.h, MODE[grp]);
    }
    if (!rect) { return null; }
    for (let k = 0, x = rect.x; k < u.members.length; x += bl.ws[k] + GAP, k++) {
      placed.push({ id: u.members[k].id, x: x, y: rect.y + bl.h - bl.hs[k], w: bl.ws[k], h: bl.hs[k] });
    }
    free = ctx.P.cut(free, pad(rect, GAP));
  }
  return { placed: placed, free: free };
}

function rowArea(area, W) {
  return W < 1 ? { x0: area.x0, y0: area.y0, x1: Math.round(area.x0 + (area.x1 - area.x0) * W), y1: area.y1 } : area;
}

/** 배율 s · 시작 y · 줄 폭 W 로 줄을 놓고 남은 칸을 채운다. strict 면 글자 하한을 지키는 크기만 쓴다. 실패하면 null. */
function evaluate(ctx, cfg, s, y0, W, strict) {
  const P = ctx.P, area = ctx.area;
  const sh = cfg.rows.length ? P.shelves(cfg.rows, s, rowArea(area, W), ctx.blocks, y0, GAP, true) : { placed: [], bands: [], rest: [] };
  if (!sh) { return null; }
  let mainH = 0, free = ctx.free0, got = null;
  sh.placed.forEach(function (p) { mainH = Math.max(mainH, p.h); });
  mainH = mainH || Math.max(1, Math.round(s * ctx.tallest));
  sh.bands.forEach(function (b) { free = P.cut(free, pad(b, GAP)); });
  const list = sh.rest.map(function (u) { return { unit: u, fixed: true }; })
    .concat(cfg.extra.concat(ctx.tail).map(function (u) { return { unit: u }; }));
  for (let f = 0; f < (strict ? ctx.floors.length : 1) && !got; f++) {   // 글자 9.5px 로 먼저, 안 되면 하한까지
    for (let k = 0; k < SHRINK.length && !got; k++) { got = fill(ctx, free, list, mainH, s, strict, SHRINK[k], ctx.floors[f]); }
  }
  if (!got || (strict && !ctx.hasText && ctx.hasRows && mainH < FALLBACK_H)) { return null; }
  let placed = sh.placed.concat(got.placed), byId = {}, cover = 0, planR = 1, minText = Infinity, hole = 0;
  ctx.g.all.forEach(function (it) { byId[it.id] = it; });
  placed.forEach(function (p) {
    const it = byId[p.id];
    cover += p.w * p.h;
    minText = Math.min(minText, textPx(it, p.h / it.nh));
    if (it.kind === 'plan') { planR = Math.min(planR, p.h / mainH); }
  });
  got.free.forEach(function (f) { hole = Math.max(hole, f.w * f.h); });
  // 글자를 지킬 때: 채운 넓이 + 큰 그림 줄 높이 − 가장 큰 빈 칸 + 평면 크기 + 가장 작은 글자(9.5px 까지). 못 지킬 때: 가장 작은 글자
  const good = minText === Infinity ? 1 : Math.max(0, Math.min(1, (minText - ctx.minText) / (ctx.good - ctx.minText)));
  const score = strict ? (cover - 0.5 * hole) / ctx.usable + 0.6 * mainH / (area.y1 - area.y0) + 0.1 * Math.min(1, planR / 0.8) +
    0.2 * good : (minText === Infinity ? mainH / 20 : minText) + 0.01 * cover / ctx.usable;
  return { placed: placed, scale: s, mainH: mainH, minText: minText === Infinity ? null : Math.round(minText * 10) / 10, score: score };
}

/** 재 볼 배율(큰 것부터): 줄에 다 들어가는 가장 큰 배율에서 0.93배씩 + 그보다 크게(뒤쪽 묶음은 빈 칸으로) 첫 묶음이 들어가는 배율부터. */
function scales(ctx, cfg, y0, W, lo, strict) {
  const area = ctx.area, ra = rowArea(area, W), rows = flat(cfg.rows), out = [];
  let hi = Math.min(MAX_UP, (area.y1 - y0) / (rows.length ? unitH({ members: rows }) : ctx.tallest));
  cfg.rows.forEach(function (u) { hi = Math.min(hi, (ra.x1 - ra.x0) / block(u, 1).w); });
  if (!(hi > 0)) { return out; }
  const all = ctx.P.maxScale(cfg.rows, ra, ctx.blocks, y0, GAP, hi);
  for (let j = 0; all > 0 && j < (strict ? STEPS : STEPS + 4); j++) { out.push(all * Math.pow(0.93, j)); }
  for (let s = hi; s > all * 1.001 && s >= lo && out.length < 2 * MAX_TRY; s *= 0.93) { out.push(s); }
  out.sort(function (a, b) { return b - a; });
  return out.filter(function (v, i) { return v >= lo - 1e-9 && (!i || v < out[i - 1] * 0.995); }).slice(0, MAX_TRY);
}

function search(ctx, strict, probe) {
  let best = null;
  ctx.variants.forEach(function (cfg) {
    let lo = 0;
    flat(cfg.rows).forEach(function (m) { if (strict && m.tx > 0) { lo = Math.max(lo, ctx.minText / m.tx); } });
    ctx.starts.forEach(function (y0) {
      WIDTHS.forEach(function (W) {
        if (W < 1 && cfg.rows.length < 2) { return; }   // 묶음 하나면 줄 폭을 좁혀도 같다
        scales(ctx, cfg, y0, W, lo, strict).forEach(function (s) {
          if (probe && best) { return; }
          const c = evaluate(ctx, cfg, s, y0, W, strict);
          if (c && (!best || c.score > best.score + 1e-9)) { best = c; }
        });
      });
    });
  });
  return best;
}

/** 아무 후보도 안 되면: 가장 큰 빈 칸에 바둑판으로(장애물·자재표 자리는 그대로 피함). */
function grid(ctx) {
  let f = null;
  ctx.free0.forEach(function (r) { if (!f || r.w * r.h > f.w * f.h) { f = r; } });
  const all = flat(ctx.g.units).concat(ctx.g.plan, ctx.g.small, ctx.g.photo), n = all.length;
  if (!f || !n) { return null; }
  const cols = Math.max(1, Math.ceil(Math.sqrt(n * f.w / f.h))), rowsN = Math.ceil(n / cols);
  const cw = Math.floor((f.w - GAP * (cols - 1)) / cols), ch = Math.floor((f.h - GAP * (rowsN - 1)) / rowsN);
  if (cw < 2 || ch < 2) { return null; }
  let minText = Infinity, placed = all.map(function (it, i) {
    const sc = Math.min(cw / it.nw, ch / it.nh, MAX_UP);
    minText = Math.min(minText, textPx(it, sc));
    return { id: it.id, x: f.x + (i % cols) * (cw + GAP), y: f.y + Math.floor(i / cols) * (ch + GAP),
      w: Math.max(1, Math.floor(it.nw * sc)), h: Math.max(1, Math.floor(it.nh * sc)) };
  });
  return { placed: placed, scale: 0, mainH: ch, minText: minText === Infinity ? null : Math.round(minText * 10) / 10 };
}

export function arrange(items, area, obstacles, opts) {
  const P = window.FomsPartPack, o = opts || {};
  const minText = o.minText > 0 ? o.minText : MIN_TEXT;
  const none = { placed: [], scale: 0, mainH: 0, minText: null, crowded: false, guess: {}, why: '', photo: null };
  if (!P || !area || !(area.x1 - area.x0 > 40) || !(area.y1 - area.y0 > 40)) { return none; }
  const g = groups(items);
  if (!g.all.length) { return none; }
  const ctx = context(P, g, area, obstacles, o.reserve || null, minText, !!o.probe);
  let best = search(ctx, true, !!o.probe), crowded = !best, why = '', photo = Infinity, kind = {};
  if (!best && o.probe) { return { placed: [], scale: 0, mainH: 0, minText: null, crowded: true, guess: g.guess }; }
  // 사진 하한만 빼면 글자는 지켜지나 — 그러면 그 배치(사진만 작게)를 '그래도 이 시트에' 로 쓴다
  if (!best) { ctx.photoMin = 0; best = search(ctx, true, false); why = best ? 'photo' : 'text'; }
  best = best || search(ctx, false, false) || grid(ctx);
  if (!best) { return none; }
  if (!ctx.hasText && ctx.hasRows && best.mainH < FALLBACK_H) { crowded = true; why = 'text'; }
  g.all.forEach(function (it) { kind[it.id] = it.label; });
  best.placed.forEach(function (p) { if (kind[p.id] === '사진') { photo = Math.min(photo, p.h); } });
  return { placed: best.placed, scale: Math.round(best.scale * 10000) / 10000, mainH: best.mainH, minText: best.minText,
    crowded: crowded, guess: g.guess, why: why, photo: photo === Infinity ? null : photo };
}

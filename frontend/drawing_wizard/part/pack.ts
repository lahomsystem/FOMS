// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 그림 조각 — part-pack. */

const MIN_FREE = 8; // 이보다 얇은 빈 칸은 버린다

export function hit(a, b) {
  return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
}

/** 가로 띠 [y, y+h] 에서 장애물을 뺀 빈 구간 [[x0, x1], …] (왼쪽부터). */
export function segments(area, y, h, obstacles) {
  let segs = [[area.x0, area.x1]];
  obstacles.forEach(function (o) {
    if (!(o.y < y + h && y < o.y + o.h)) { return; }
    const next = [];
    segs.forEach(function (s) {
      if (o.x >= s[1] || o.x + o.w <= s[0]) { next.push(s); return; }
      if (o.x > s[0]) { next.push([s[0], o.x]); }
      if (o.x + o.w < s[1]) { next.push([o.x + o.w, s[1]]); }
    });
    segs = next;
  });
  return segs;
}

/** 줄마다 그 줄에서 가장 높은 그림 높이로 줄이고, 장애물에 안 걸리면 윗줄 바로 아래로 당긴다(그림은 줄 바닥에 맞춤). */
function compact(bands, obstacles, gap) {
  let prev = null;
  bands.forEach(function (b) {
    let hk = 0, y = b.y;
    b.items.forEach(function (p) { hk = Math.max(hk, p.h); });
    if (prev != null && prev + gap < y) {
      const ny = prev + gap;
      const free = b.items.every(function (p) {
        const r = { x: p.x, y: ny + hk - p.h, w: p.w, h: p.h };
        return !obstacles.some(function (o) { return hit(r, o); });
      });
      if (free) { y = ny; }
    }
    b.items.forEach(function (p) { p.y = Math.round(y + hk - p.h); });
    b.y = Math.round(y); b.h = hk;
    prev = b.y + hk;
    delete b.items;
  });
  return prev;
}

/**
 * 모듈 묶음을 같은 픽셀 배율 s 로 줄마다 왼쪽부터 놓는다. 자리 찾기는 가장 높은 그림 높이의 띠로 하고,
 * 다 놓은 뒤 줄마다 제 높이로 줄여 위로 당긴다. 그림은 줄 바닥에 맞춘다.
 * units: [{ members: [{ id, nw, nh }] }] (놓는 순서대로). gap: 짝 안 간격, 묶음 사이는 그 두 배.
 * 반환 { placed: [{id,x,y,w,h}], rowH, bottom, bands: 줄마다 그림이 차지한 띠 [{x,y,w,h}], rest: [] } 또는 null(칸 아래로 넘침).
 * spill 이면 넘치는 묶음부터 끝까지를 rest 로 돌려준다(남은 빈 칸에 같은 배율로 놓으라고) — 하나도 못 놓으면 null.
 */
export function shelves(units, s, area, obstacles, y0, gap, spill) {
  let rowH = 0;
  units.forEach(function (u) {
    u.members.forEach(function (m) { rowH = Math.max(rowH, Math.max(1, Math.round(m.nh * s))); });
  });
  let placed = [], bands = [], rest = [], y = y0, segs = segments(area, y, rowH, obstacles), si = 0;
  let x = segs.length ? segs[0][0] : area.x0;
  for (let k = 0; k < units.length; k++) {
    const ws = units[k].members.map(function (m) { return Math.max(1, Math.round(m.nw * s)); });
    const uw = ws.reduce(function (a, b) { return a + b; }, 0) + gap * (ws.length - 1);
    for (let guard = 0; ; guard++) {
      if (y + rowH > area.y1 || guard > 60) {
        if (!spill || !k) { return null; }
        rest = units.slice(k);
        break;
      }
      while (si < segs.length && x + uw > segs[si][1]) {
        si++;
        if (si < segs.length) { x = Math.max(x, segs[si][0]); }
      }
      if (si < segs.length) { break; }
      y += rowH + gap;   // 다음 줄
      segs = segments(area, y, rowH, obstacles); si = 0;
      x = segs.length ? segs[0][0] : area.x0;
    }
    if (rest.length) { break; }
    let band = bands[bands.length - 1];
    if (!band || band.top !== y) { band = { x: Math.round(x), y: Math.round(y), top: y, w: 0, h: rowH, items: [] }; bands.push(band); }
    for (let i = 0; i < ws.length; i++) {
      const m = units[k].members[i], hh = Math.max(1, Math.round(m.nh * s));
      const p = { id: m.id, x: Math.round(x), y: Math.round(y + rowH - hh), w: ws[i], h: hh };
      placed.push(p); band.items.push(p);
      x += ws[i] + gap;
    }
    band.w = Math.round(x - gap) - band.x;
    x += gap;   // 모듈 사이는 짝 사이보다 조금 더 띄운다
  }
  const bottom = bands.length ? compact(bands, obstacles, gap) : y0;
  bands.forEach(function (b) { delete b.top; });
  return { placed: placed, rowH: rowH, bottom: bottom, bands: bands, rest: rest };
}

/** 묶음이 모두 줄에 들어가는 가장 큰 배율(hi 이하, 이분 탐색). 묶음이 없으면 hi, 하나도 안 되면 0. */
export function maxScale(units, area, obstacles, y0, gap, hi) {
  const fits = function (s) { return !!shelves(units, s, area, obstacles, y0, gap); };
  if (!units.length || fits(hi)) { return hi; }
  let lo = 0.004;
  if (!fits(lo)) { return 0; }
  for (let k = 0; k < 18; k++) { const mid = (lo + hi) / 2; if (fits(mid)) { lo = mid; } else { hi = mid; } }
  return lo;
}

/** 빈 사각형 목록에서 r 을 뺀다(최대 빈 사각형 방식). 얇은 칸·다른 칸 안에 든 칸은 버린다. */
export function cut(free, r) {
  let out = [];
  free.forEach(function (f) {
    if (!hit(f, r)) { out.push(f); return; }
    if (r.x > f.x) { out.push({ x: f.x, y: f.y, w: r.x - f.x, h: f.h }); }
    if (r.x + r.w < f.x + f.w) { out.push({ x: r.x + r.w, y: f.y, w: f.x + f.w - r.x - r.w, h: f.h }); }
    if (r.y > f.y) { out.push({ x: f.x, y: f.y, w: f.w, h: r.y - f.y }); }
    if (r.y + r.h < f.y + f.h) { out.push({ x: f.x, y: r.y + r.h, w: f.w, h: f.y + f.h - r.y - r.h }); }
  });
  out = out.filter(function (f) { return f.w > MIN_FREE && f.h > MIN_FREE; });
  return out.filter(function (f, i) {
    for (let j = 0; j < out.length; j++) {
      const g = out[j];
      if (j === i || g.x > f.x || g.y > f.y || g.x + g.w < f.x + f.w || g.y + g.h < f.y + f.h) { continue; }
      const same = g.x === f.x && g.y === f.y && g.w === f.w && g.h === f.h;
      if (!same || j < i) { return false; }   // 똑같은 칸은 앞의 것 하나만 남긴다
    }
    return true;
  });
}

/** 칸 전체에서 장애물·놓인 그림(pad 만큼 띄움)을 뺀 빈 사각형 목록. */
export function freeRects(area, blocks, pad) {
  const p = pad || 0;
  let free = [{ x: area.x0, y: area.y0, w: area.x1 - area.x0, h: area.y1 - area.y0 }];
  blocks.forEach(function (b) { free = cut(free, { x: b.x - p, y: b.y - p, w: b.w + 2 * p, h: b.h + 2 * p }); });
  return free;
}

/**
 * ww×hh 가 들어가는 빈 칸 하나를 고른다. 없으면 null.
 * mode 'left' = 가장 왼쪽(사진을 한쪽에 모음), 'fit' = 가장 꼭 맞는 칸(입체·평면), 'top' = 가장 위(작은 그림끼리).
 */
export function pick(free, ww, hh, mode) {
  let best = null, key = null;
  free.forEach(function (f) {
    if (f.w < ww || f.h < hh) { return; }
    const k = mode === 'left' ? [f.x, f.y] : (mode === 'fit' ? [f.w * f.h - ww * hh, f.y, f.x] : [f.y, f.x]);
    let better = !key;
    for (let i = 0; !better && i < k.length; i++) {
      if (k[i] < key[i]) { better = true; } else if (k[i] > key[i]) { break; }
    }
    if (better) { best = f; key = k; }   // 똑같으면 앞의 칸
  });
  return best ? { x: best.x, y: best.y, w: ww, h: hh } : null;
}

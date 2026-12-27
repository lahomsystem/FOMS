// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 그림 조각 — part-split. */

const KINDS = ['front', 'iso', 'other', 'plan', 'small', 'photo'];

function fits(list, geo, minText) {
  if (!list.length) { return true; }
  const res = window.FomsPartLayout.arrange(list, geo.area, geo.obstacles, { reserve: geo.reserve, minText: minText, probe: true });
  return res.placed.length > 0 && !res.crowded;
}

/** 놓는 순서대로 묶음 목록 [{ kind, items }] — 짝은 한 묶음. */
function pieces(items) {
  const g = window.FomsPartLayout.groups(items), byId = {};
  (items || []).forEach(function (it) { if (it) { byId[it.id] = it; } });
  const pick = function (m) { return byId[m.id]; };
  const out = g.units.map(function (u) { return { kind: u.kind, items: u.members.map(pick) }; });
  ['plan', 'small', 'photo'].forEach(function (k) {
    g[k].forEach(function (m) { out.push({ kind: k, items: [pick(m)] }); });
  });
  return out;
}

function flat(list) { return list.reduce(function (a, p) { return a.concat(p.items); }, []); }

function count(list) {
  const c = { n: 0 };
  KINDS.forEach(function (k) { c[k] = 0; });
  list.forEach(function (p) {
    c.n += p.items.length;
    c[p.kind] += p.kind === 'front' ? 1 : p.items.length;   // 정면은 묶음(모듈) 수, 나머지는 장수
  });
  return c;
}

function plan(items, first, next, opts) {
  const o = opts || {}, max = Math.max(1, Math.floor(o.maxSheets || 10)), minText = o.minText;
  let rest = pieces(items), sheets = [], ok = true;
  while (rest.length) {
    const geo = sheets.length ? next : first;
    if (sheets.length >= max - 1) {   // 마지막 시트 — 남은 것을 모두
      ok = ok && fits(flat(rest), geo, minText);
      sheets.push(rest);
      break;
    }
    let lo = 0, hi = rest.length;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (fits(flat(rest.slice(0, mid)), geo, minText)) { lo = mid; } else { hi = mid - 1; }
    }
    if (!lo) { lo = 1; ok = false; }   // 한 묶음도 글자를 못 지킨다 — 그 묶음만 따로(작게라도)
    const sheet = rest.slice(0, lo);
    rest = rest.slice(lo);
    for (let i = 0; i < rest.length && ok;) {   // 뒤쪽 묶음 중 더 들어가는 것(정면 모듈은 순서를 지키려고 빼고)
      const p = rest[i];
      if (p.kind !== 'front' && fits(flat(sheet.concat([p])), geo, minText)) {
        sheet.push(p);
        rest.splice(i, 1);
      } else { i++; }
    }
    sheets.push(sheet);
  }
  return {
    sheets: sheets.map(function (s) { return flat(s).map(function (it) { return it.id; }); }),
    ok: ok,
    counts: sheets.map(count)
  };
}

export {};

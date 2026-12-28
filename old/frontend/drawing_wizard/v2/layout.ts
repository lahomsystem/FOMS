/**
 * 틀 두 가지(위 띠형 · 왼쪽 기둥형)를 모두 셈해 그림이 크게 나오는 쪽을 고른다. 화면은 건드리지 않는다.
 * - 위 띠형: 위에 사진 · 자재와 특이 사항 · 상세 · 평면을 한 줄로 놓고 그 아래가 큰 그림 칸이다. 왼쪽 기둥형: 왼쪽에 사진 · 상세 · 평면을 쌓고,
 *   오른쪽 위에 자재 · 특이 사항, 그 아래에 큰 그림을 놓는다. 강조 문구는 늘 오른쪽 위다. 큰 그림이 없으면 상세와 평면이 그 자리를 쓴다.
 * - 띠 높이와 기둥 폭을 여러 값으로 재 본다. 점수 = 가장 작은 그림의 비율 + 큰 그림 비율의 절반 − 작은 치수 글자와 빈자리의 벌점.
 *   비율은 같은 그림을 예전 화면의 자동 배치로 놓았을 때(`base`)에 견주고, 그것을 모르면 원본에 견준다.
 * - 평면과 상세를 큰 그림 칸의 빈자리로 옮긴 틀도 재 본다(`fill.ts`). 주 그림을 키우는 일은 틀을 고른 뒤 `hero.ts` 가 한다.
 * - 장애물이 있으면 종이 칸 그대로와, 장애물을 뺀 빈 사각형에서도 틀을 재고 장애물에 닿는 틀은 버린다.
 */
import type { Size } from '../core/types';
import { penalty, subsets } from './fill';
import { choose } from './hero';
import { AREA, bigGroups, CROWD_PCT, MIN_TEXT } from './layout-base';
import { band, column } from './layout-frames';
import { areas, hits } from './pack';
import type { Draft, Inputs, Known, LayoutInput, LayoutOptions, Layouts, Move, Pic, PicSlot, Scored, Template } from './types';

/** 틀에서 잰 가장 작은 것들. 없으면 Infinity 다. */
interface Least { pct: Record<string, number>; minPct: number; minId: string | null; mainPct: number; minText: number }

/** 기준에 견준 크기. 기준은 있는데 이 그림의 것만 없으면 null. */
function pctOf(m: Move, it: Known, base: Size | undefined, hasBase: boolean): number | null {
  if (!hasBase) { return m.h / it.nh; }
  return base && base.h > 0 ? m.h / base.h : null;
}

/** 큰 그림 비율을 재는 그림인가. 주 그림을 키운 틀에서는 주 그림만 잰다. */
function isMain(res: Draft, it: Known, id: string): boolean {
  return (it.slot === 'main' || it.slot === 'iso') && (!res.hero || res.hero.indexOf(id) >= 0);
}

function least(res: Draft, inp: Inputs, hasBase: boolean): Least {
  const low: Least = { pct: {}, minPct: Infinity, minId: null, mainPct: Infinity, minText: Infinity };
  res.moves.forEach(function (m) {
    const it = inp.byId[m.id];
    if (!it || !(it.nh > 0)) { return; }
    const p = pctOf(m, it, inp.base[m.id], hasBase);
    if (p !== null) { low.pct[m.id] = p; }
    if (it.slot === 'photo' || it.slot === 'unsorted') { return; }   // 사진 · 종류를 고르기 전 그림은 '가장 작은 그림'에서 뺀다
    if (p !== null) {
      if (p < low.minPct) { low.minPct = p; low.minId = m.id; }
      if (isMain(res, it, m.id)) { low.mainPct = Math.min(low.mainPct, p); }
    }
    if (it.tx > 0) { low.minText = Math.min(low.minText, it.tx * m.h / it.nh); }
  });
  return low;
}

function known(v: number): number | null { return v === Infinity ? null : v; }

/** 틀에 점수를 매긴다. 받은 틀에 바로 적는다. */
function score(res: Draft, inp: Inputs, o: LayoutOptions): Scored {
  const hasBase = Object.keys(inp.base).length > 0, { pct, minPct, minId, mainPct, minText } = least(res, inp, hasBase);
  const lim = o.minText && o.minText > 0 ? o.minText : MIN_TEXT, mp = known(minPct) ?? 1;
  const points = mp + 0.5 * (known(mainPct) ?? mp) - (minText < lim ? 2 + (lim - minText) : 0);
  const blank = o.raw ? 0 : penalty(res, inp);   // 주 그림을 키우며 다시 놓을 틀은 빈자리를 보지 않는다
  return Object.assign(res, {
    pct: pct, pctBase: hasBase ? 'v1' as const : 'natural' as const, minPct: known(minPct), minId: minId, mainPct: known(mainPct),
    minText: known(Math.round(minText * 10) / 10), score: points - blank,
    crowded: (hasBase && minPct < CROWD_PCT) || minText < lim,
  });
}

/** 점수가 가장 높은 틀. 점수가 같으면 tie 가 큰 쪽이고, tie 가 없으면 먼저 잰 쪽이다. */
function best(list: (Draft | null)[], inp: Inputs, o: LayoutOptions, tie?: (res: Draft) => number): Scored | null {
  let top: Scored | null = null;
  for (const draft of list) {
    if (!draft) { continue; }
    const r = score(draft, inp, o);
    if (!top || r.score > top.score + 1e-9 || (tie && r.score > top.score - 1e-9 && tie(r) > tie(top) + 1)) { top = r; }
  }
  return top;
}

function inputsOf(input: LayoutInput): Inputs {
  const byId: Inputs['byId'] = {};
  function mark(list: Pic[], slot: PicSlot): void { list.forEach(function (it) { byId[it.id] = { nw: it.nw, nh: it.nh, tx: it.tx, slot: slot }; }); }
  (['photo', 'detail', 'plan', 'unsorted'] as const).forEach(function (k) { mark(input[k], k); });
  input.units.forEach(function (u) { mark(u.members, u.slot); });
  return { ...input, area: AREA, full: AREA, byId: byId };
}

/** 재 본 틀. 장애물에 닿는 것은 null 이다. */
interface Tried {
  /** 띠 높이와 기둥 폭만 바꾼 것. */
  bands: (Draft | null)[];
  cols: (Draft | null)[];
  /** 띠의 상세를 두 줄로 접은 것까지. 머리만 있는 띠는 넣지 않는다. */
  folds: (Draft | null)[];
  /** 평면과 상세를 빈자리로 옮긴 것. */
  movedBands: (Draft | null)[];
  movedCols: (Draft | null)[];
}

/** 지금 칸(`inp.area`)에서 띠 높이와 기둥 폭을 바꿔 가며 틀을 만든다. */
function tryArea(inp: Inputs, o: LayoutOptions, movings: PicSlot[][], tried: Tried): void {
  const top = 0.55 * (inp.area.y1 - inp.area.y0), wide = 0.45 * (inp.area.x1 - inp.area.x0), fold = inp.detail.length > 1;
  function clear(r: Draft | null): Draft | null { return r && hits(r, inp.obstacles) ? null : r; }
  for (let v = 64; v <= top; v += 8) {
    const one = clear(band(inp, o, v));
    tried.bands.push(one);
    tried.folds.push(one);
    if (fold) { tried.folds.push(clear(band(inp, o, v, true))); }
  }
  tried.bands.push(clear(band(inp, o, 0)));
  for (let v = 160; v <= wide; v += 12) { tried.cols.push(clear(column(inp, o, v))); }
  movings.forEach(function (moved) {   // 틀 수가 몇 배로 늘어 눈금은 두 배 성기게 잰다
    for (let v = 64; v <= top; v += 16) {
      tried.movedBands.push(clear(band(inp, o, v, false, moved)));
      if (fold && moved.indexOf('detail') < 0) { tried.movedBands.push(clear(band(inp, o, v, true, moved))); }
    }
    for (let v = 160; v <= wide; v += 24) { tried.movedCols.push(clear(column(inp, o, v, moved))); }
  });
}

function tryAll(inp: Inputs, o: LayoutOptions): Tried {
  const tried: Tried = { bands: [], cols: [], folds: [], movedBands: [], movedCols: [] };
  const small = (['detail', 'plan'] as const).filter(function (k) { return inp[k].length; });
  const movings = inp.units.length ? subsets(small).slice(1) : [];
  areas(inp.full, inp.obstacles).forEach(function (area) {
    inp.area = area;
    tryArea(inp, o, movings, tried);
  });
  inp.area = inp.full;
  return tried;
}

/** 추천할 틀. 둘 다 놓이면 빈자리까지 본 점수(`scores`)로 고른다. */
function recommended(out: Record<Template, Scored | null>, plain: Record<Template, Scored | null>, scores: Record<Template, number>): Template | '' {
  if (plain.band && plain.column) { return scores.column > scores.band + 0.005 ? 'column' : 'band'; }
  if (out.band) { return 'band'; }
  return out.column ? 'column' : '';
}

/** 띠형과 기둥형을 모두 재 보고, 놓을 틀과 추천할 틀을 준다. */
export function compute(input: LayoutInput, o: LayoutOptions): Layouts {
  const inp = inputsOf(input), tried = tryAll(inp, o);
  const cands = { band: tried.folds.concat(tried.movedBands), column: tried.cols.concat(tried.movedCols) };
  const kit = { groups: bigGroups(inp).groups, score: function (r: Draft): Scored { return score(r, inp, o); }, cands: cands };
  function fill(r: Draft): number { return r.moves.reduce(function (a, m) { return a + (inp.byId[m.id] ? m.w * m.h : 0); }, 0); }
  // 주 그림을 키울 틀은 빈자리를 빼지 않은 점수로, 고르게 놓을 틀은 뺀 점수로 고른다. 같은 틀에 두 번 매기므로 이 차례를 지킨다.
  const raw = { ...o, raw: true }, plain = { band: best(tried.bands, inp, raw), column: best(tried.cols, inp, raw) };
  const even = { band: best(cands.band, inp, o, fill), column: best(cands.column, inp, o, fill) };
  const scores = { band: even.band ? even.band.score : 0, column: even.column ? even.column.score : 0 };   // 키우면 점수가 바뀌니 먼저 적어 둔다
  const out: Record<Template, Scored | null> = {
    band: choose(plain.band, even.band, inp, o, kit), column: choose(plain.column, even.column, inp, o, kit),
  };
  const rec = recommended(out, plain, scores), pref = o.prefer || '';
  return { ...out, rec: rec, best: pref && out[pref] ? pref : rec };
}

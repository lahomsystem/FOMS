/**
 * 큰 그림 칸에서 원본 넓이가 두드러지게 큰 묶음(주 그림) 하나를 크게 놓고, 나머지는 남은 자리에 같은 배율로 놓는 셈. 화면은 건드리지 않는다.
 * - 저절로 키울 때는 치수 글자가 읽히고 나머지가 지금보다 너무 작아지지 않는 만큼만 키운다. 조금 커지려고 칸 모양을 바꾸지는 않는다.
 * - 사람이 막대로 정한 크기에는 그 기준을 쓰지 않는다. 100% 는 고르게 놓았을 때의 높이다.
 * - 고른 틀 하나만 키우면 칸 모양이 주 그림과 맞지 않아 옆이 통째로 빌 수 있다. 그래서 다른 틀에서도 키워 보고 나은 것을 고른다.
 */
import { place } from './fill';
import { CROWD_PCT, MIN_TEXT, picsOf } from './layout-base';
import { block, GAP, HEAD, search, shelves, tCap, unitH, type Block, type Shelves } from './pack';
import type { Draft, Group, HeroKit, HeroSize, Inputs, LayoutOptions, Look, Move, Scored, SlotBox, SlotKey, Unit } from './types';

export const LEAD = 1.3;
export const RATIO = 0.5;
export const GAIN = 1.15;
export const RMIN = 0.2;
const PER = 5;
const DROP = 0.1;
const PHOTO_H = 200; // 사진이 이보다 낮아지면 손해로 친다. `fill.ts` 의 사진 벌점과 같은 값이다

interface PackOptions {
  /** 나머지가 주 그림에 견주어 얼마까지 작아져도 되는지. */
  ratio?: number;
  /** 그림마다 지켜야 하는 높이. */
  minH?: Record<string, number>;
  /** 두드러지지 않아도 가장 큰 묶음을 키운다. */
  free?: boolean;
  /** 주 그림을 이 높이까지만 키운다. */
  goal?: number;
}

/** 주 그림을 키워 놓은 칸. */
interface HeroPack { placed: Move[]; slots: SlotBox[]; w: number; h: number; t: number; hero: string[] }

/** 키울 묶음과 나머지. `single` 은 칸이 하나뿐이라 머리도 하나라는 뜻이다. */
interface Choice { key: SlotKey; unit: Unit; rest: Group[]; single: boolean }

/** 주 그림과 나머지를 놓은 모습. 나머지는 (rx, ry)부터다. */
interface Split { b: Block; r: Shelves; rx: number; ry: number }

function areaOf(u: Unit): number { return u.members.reduce(function (s, m) { return s + m.nw * m.nh; }, 0); }

/** 키울 묶음을 고른다. 두드러진 것이 없거나 제 칸에 혼자가 아니면 null. */
function chooseHero(list: Group[], free: boolean): Choice | null {
  const ranked = list.flatMap(function (g) { return g.units.map(function (u) { return { g: g, u: u, area: areaOf(u) }; }); })
    .sort(function (a, b) { return b.area - a.area; });
  const [hero, next] = ranked, single = list.length === 1;
  if (!hero || !next || (!free && hero.area < LEAD * next.area)) { return null; }
  if (!single && hero.g.units.length > 1) { return null; }
  const rest = single ? [{ key: hero.g.key, units: hero.g.units.filter(function (u) { return u !== hero.u; }) }]
    : list.filter(function (g) { return g !== hero.g; });
  return { key: hero.g.key, unit: hero.u, rest: rest, single: single };
}

/** 값 t 로 놓아 보는 두 가지 방법. 들어가지 않으면 null 을 준다. */
function waysOf({ unit, rest, single }: Choice, W: number, H: number, same: boolean, o: PackOptions): ((t: number) => Split | null)[] {
  const minH = o.minH || {}, ratio = o.ratio && o.ratio > 0 ? o.ratio : RATIO, head = single ? 0 : HEAD, Hc = single ? H - HEAD : H;
  function others(w: number, h: number, t: number): Shelves | null {
    const r = shelves(rest, w, h, same, single, o.goal ? t : 0);
    return r && r.t >= ratio * t && r.placed.every(function (p) { return !((minH[p.id] ?? 0) > p.h); }) ? r : null;
  }
  return [
    function (t) {   // 주 그림 왼쪽 · 나머지 오른쪽
      const b = block(unit, t, same);
      if (head + b.h > Hc || b.w + GAP >= W) { return null; }
      const r = others(W - b.w - GAP, Hc, t);
      return r && { b: b, r: r, rx: b.w + GAP, ry: 0 };
    },
    function (t) {   // 주 그림 위 · 나머지 아래
      const b = block(unit, t, same), hh = head + b.h;
      if (b.w > W || hh + GAP >= Hc) { return null; }
      const r = others(W, Hc - hh - GAP, t);
      return r && { b: b, r: r, rx: 0, ry: hh + GAP };
    }
  ];
}

/** 주 그림이 더 크게 나오는 방법. 막대로 정한 크기에 둘 다 닿으면 나머지가 더 크게 나오는 쪽이다. */
function largest(ways: ReturnType<typeof waysOf>, cap: number, goal: number): { t: number; at: Split } | null {
  let top: { t: number; at: Split } | null = null;
  for (const way of ways) {
    const t = search(cap, function (v) { return !!way(v); }), at = t > 0 ? way(t) : null;
    if (at && (!top || t > top.t || (goal && t === top.t && at.r.t > top.at.r.t))) { top = { t: t, at: at }; }
  }
  return top;
}

/** 칸 W × H 안에 주 그림을 키워 놓는다. 키울 것이 없거나 들어가지 않으면 null. */
export function pack(groups: Group[], W: number, H: number, same: boolean, opts?: PackOptions): HeroPack | null {
  const o = opts || {}, goal = o.goal || 0, choice = chooseHero(groups.filter(function (g) { return g.units.length; }), !!o.free);
  if (!choice) { return null; }
  const { unit } = choice, all = tCap([unit], same), wanted = same ? goal / unitH(unit) : goal;
  const pick = largest(waysOf(choice, W, H, same, o), goal > 0 ? Math.min(all, wanted) : all, goal);
  return pick && { ...spread(choice, pick.at), t: pick.t, hero: unit.members.map(function (m) { return m.id; }) };
}

/** 고른 방법대로 그림과 칸의 자리를 잡는다. */
function spread({ key, unit, single }: NonNullable<ReturnType<typeof chooseHero>>, { b, r, rx, ry }: Split): Omit<HeroPack, 't' | 'hero'> {
  const top = single ? HEAD : 0, head = single ? 0 : HEAD;
  let x = 0, w = 0, h = 0;
  const placed = unit.members.map(function (m, k): Move {
    const one = { id: m.id, x: x, y: HEAD + b.h - b.hs[k]!, w: b.ws[k]!, h: b.hs[k]! };
    x += one.w + GAP;
    return one;
  }).concat(r.placed.map(function (p) { return { id: p.id, x: p.x + rx, y: p.y + top + ry, w: p.w, h: p.h }; }));
  placed.forEach(function (p) { w = Math.max(w, p.x + p.w); h = Math.max(h, p.y + p.h); });
  const slots = single ? [{ key: key, x: 0, y: 0, w: w, h: h }]
    : [{ key: key, x: 0, y: 0, w: b.w, h: head + b.h }].concat(r.slots.map(function (s) {
      return { key: s.key, x: s.x + rx, y: s.y + ry, w: s.w, h: s.h };
    }));
  return { placed: placed, slots: slots, w: w, h: h };
}

/** ids 의 그림 가운데 가장 큰 높이. */
function tall(ids: string[], list: Move[]): number {
  return list.reduce(function (h, p) { return ids.indexOf(p.id) >= 0 ? Math.max(h, p.h) : h; }, 0);
}

/** 빈자리를 채운 틀에서 옮겨 넣은 칸(평면 · 상세)을 뺀 모습. 주 그림을 키운 뒤 남은 빈자리에 다시 넣는다. */
function strip(res: Scored, inp: Inputs): Pick<Draft, 'moves' | 'slots'> {
  const keys = new Set<SlotKey>(res.fillKeys), gone = new Set((res.fillKeys || []).flatMap(function (k) { return picsOf(inp, k); }).map(function (it) { return it.id; }));
  return { moves: res.moves.filter(function (m) { return !gone.has(m.id); }), slots: res.slots.filter(function (s) { return !keys.has(s.key); }) };
}

/** 큰 그림들이 지켜야 하는 높이. 치수 글자가 읽히고 기준보다 너무 작아지지 않는 높이인데, 이미 그보다 작으면 지금 높이다. */
function floors(cur: Move[], inp: Inputs, lim: number): Record<string, number> {
  const out: Record<string, number> = {};
  cur.forEach(function (m) {
    const it = inp.byId[m.id], base = inp.base[m.id], text = it && it.tx > 0 && it.nh > 0 ? lim * it.nh / it.tx : 0;
    out[m.id] = Math.min(base && base.h > 0 ? Math.max(text, CROWD_PCT * base.h) : text, m.h);
  });
  return out;
}

/** 틀 하나를 키워 보는 동안의 것. */
interface Work {
  inp: Inputs;
  o: LayoutOptions;
  kit: HeroKit;
  /** 큰 그림들의 지금 자리. 다른 칸의 것은 `rest` 다. */
  cur: Move[];
  rest: Pick<Draft, 'moves' | 'slots'>;
}

function workOf(res: Scored, inp: Inputs, o: LayoutOptions, kit: HeroKit): Work {
  const keys = new Set(kit.groups.map(function (g) { return g.key; })), { moves, slots } = res.fillKeys && res.fillKeys.length ? strip(res, inp) : res;
  const ids = new Set(kit.groups.flatMap(function (g) { return g.units; }).flatMap(function (u) { return u.members; }).map(function (m) { return m.id; }));
  return { inp: inp, o: o, kit: kit, cur: moves.filter(function (m) { return ids.has(m.id); }),
    rest: { moves: moves.filter(function (m) { return !ids.has(m.id); }), slots: slots.filter(function (s) { return !keys.has(s.key); }) } };
}

/** 막대의 범위. `even` 은 고르게 놓았을 때(100%)의 주 그림 높이, `want` 는 사람이 정한 크기(%)이고 0 이면 저절로 정한다. */
interface Range { even: number; max: number; want: number }

/** 막대로 어디까지 키울 수 있는지 잰다. 끝은 글자 크기를 따지지 않고 가장 크게 놓은 것이다. */
function rangeOf({ o, kit, cur }: Work, w: number, h: number, same: boolean, ref: Draft | null): Range {
  const top = o.quick ? null : pack(kit.groups, w, h, same, { ratio: RMIN, free: true });
  const even = top ? tall(top.hero, ref ? ref.moves : cur) || tall(top.hero, cur) : 0;
  const max = top && even > 0 ? Math.floor(100 * tall(top.hero, top.placed) / even) : 0;
  return { even: even, max: max, want: max > 100 && o.heroSize && o.heroSize > 0 ? Math.min(max, Math.max(100, Math.round(o.heroSize))) : 0 };
}

/** 주 그림이 몇 배로 커졌는지. */
function gainOf(bt: HeroPack, cur: Move[]): number {
  return bt.placed.reduce(function (gain, p) {
    const was = bt.hero.indexOf(p.id) >= 0 ? cur.find(function (m) { return m.id === p.id; }) : undefined;
    return was ? Math.min(gain, p.h / was.h) : gain;
  }, Infinity);
}

/** 큰 그림 칸을 비우고 키운 것을 넣은 틀. 옮겨 넣은 칸이 들어갈 빈자리가 없으면 null. */
function grownOf(res: Scored, { inp, kit, rest }: Work, bt: HeroPack, same: boolean): Draft | null {
  const { x, y } = res.big!, keys = res.fillKeys;
  const grown: Draft = { template: res.template, hero: bt.hero,
    moves: rest.moves.concat(bt.placed.map(function (p) { return { id: p.id, x: Math.round(x + p.x), y: Math.round(y + p.y), w: p.w, h: p.h }; })),
    slots: rest.slots.concat(bt.slots.map(function (s) { return { key: s.key, x: Math.round(x + s.x), y: Math.round(y + s.y), w: Math.round(s.w), h: Math.round(s.h) }; })) };
  return keys && keys.length && !place(grown, inp, keys, res.fillRoom || res.big!, same, kit.groups) ? null : grown;
}

/** 키울 만큼 커졌는지. 막대로 정했으면 조금만 커져도 따른다. */
function isWorth(gain: number, want: number): boolean { return gain !== Infinity && (want > 0 || gain >= GAIN); }

function sizeOf({ even, max, want }: Range, tallest: number | null): HeroSize | null {
  return max > 100 ? { min: 100, max: max, pct: tallest === null ? 100 : Math.round(100 * tallest / even), manual: want > 0 } : null;
}

/**
 * 틀의 큰 그림 칸을 주 그림이 크게 보이도록 다시 놓는다. 받은 틀에 바로 적는다.
 * '고르게' 스타일이면 틀은 그대로 두고 키운 모습만 `alt` 에 적는다. 키웠으면 고르게 놓은 모습을 `alt` 에 적는다. 오른쪽 칸이 미리보기로 쓴다.
 */
export function refine(res: Scored, inp: Inputs, o: LayoutOptions, kit: HeroKit, ref: Draft | null = null): Scored {
  const big = res.big, same = o.sameScale !== false;
  if (!big) { return res; }
  const work = workOf(res, inp, o, kit), range = rangeOf(work, big.w, big.h, same, ref), { want } = range;
  res.size = sizeOf(range, null);
  const bt = pack(kit.groups, big.w, big.h, same, want ? { ratio: RMIN, free: true, goal: range.even * want / 100 }
    : { minH: floors(work.cur, inp, o.minText && o.minText > 0 ? o.minText : MIN_TEXT) });
  const grown = bt && isWorth(gainOf(bt, work.cur), want) ? grownOf(res, work, bt, same) : null;
  if (!bt || !grown) { return res; }
  if (o.hero === false) {
    const look = kit.score({ ...res, ...grown });
    res.alt = { style: 'hero', slots: look.slots, ...measured(look, inp) };
    return res;
  }
  res.alt = { style: 'even', slots: res.slots, mainPct: res.mainPct };
  return Object.assign(kit.score(Object.assign(res, grown)), { size: sizeOf(range, tall(bt.hero, bt.placed)) });
}

function photoOf(r: Draft, inp: Inputs): number {
  return r.moves.reduce(function (h, m) { return inp.byId[m.id]?.slot === 'photo' ? Math.min(h, m.h) : h; }, Infinity);
}

/** 상세 · 평면 가운데 가장 크게 놓인 비율. 주 그림의 비율보다 크면 이상해 보인다. */
function smallOf(r: Scored, inp: Inputs): number {
  return Object.entries(r.pct).reduce(function (v, [id, p]) {
    const slot = inp.byId[id]?.slot;
    return slot === 'detail' || slot === 'plan' ? Math.max(v, p) : v;
  }, 0);
}

function measured(r: Scored, inp: Inputs): Look {
  return { mainPct: r.mainPct, minPct: r.minPct, minText: r.minText, score: r.score, photoH: photoOf(r, inp), smallMax: smallOf(r, inp) };
}

/** 주 그림을 키운 모습. '고르게' 스타일이면 미리보기에 적어 둔 것이다. 키우지 못했으면 null. */
function lookOf(r: Scored, inp: Inputs): Look | null {
  if (!r.hero) { return r.alt && r.alt.style === 'hero' ? r.alt : null; }
  const look = measured(r, inp);
  r.photoH = look.photoH;
  r.smallMax = look.smallMax;
  return look;
}

function dupe(r: Scored): Scored { return { ...r, moves: r.moves.slice(), slots: r.slots.slice() }; }

function readable(x: Pick<Look, 'minText'>): boolean { return !(x.minText != null && x.minText < MIN_TEXT); }

/**
 * 키운 모습 l 이 tl 보다 나은가. 치수 글자를 읽을 수 있는 쪽이 먼저이고, 둘 다 못 읽으면 글자가 더 큰 쪽이다.
 * 그다음은 사진과 가장 작은 그림을 너무 줄이지 않고 상세 · 평면을 주 그림보다 크게 놓지 않으면서 점수가 높은 쪽이다.
 */
function better(l: Look, tl: Look): boolean {
  const okL = readable(l), dMin = (l.minPct || 0) - (tl.minPct || 0);
  if (okL !== readable(tl)) { return okL; }
  return okL ? isBalanced(l, tl, dMin) && l.score > tl.score + 0.02 : (l.minText ?? 0) > (tl.minText ?? 0) + 0.5 && dMin >= -0.02;
}

/** 사진과 가장 작은 그림이 너무 줄지 않고, 상세 · 평면이 주 그림보다 커지지 않는지. */
function isBalanced(l: Look, tl: Look, dMin: number): boolean {
  if (l.photoH < Math.min(tl.photoH, PHOTO_H) - 2 || dMin < -DROP) { return false; }
  return !(l.smallMax > Math.max(l.mainPct ?? 0, tl.smallMax) + 0.01);
}

function isScored(r: Draft | null): r is Scored { return !!r && 'score' in r; }

/** 점수가 높은 틀부터 키워 보고, 고른 틀을 키운 모습보다 나은 것을 찾는다. 없으면 고른 틀 그대로다. */
function bestToGrow(plain: Scored, first: Look, grow: (r: Scored) => Look | null, cands: (Draft | null)[]): { win: Scored; look: Look } {
  const seen: Record<string, number> = {};
  let win = plain, look = first;
  cands.filter(isScored).sort(function (a, b) { return b.score - a.score; }).forEach(function (c) {
    const k = (c.fillKeys || []).join('+'), nth = (seen[k] || 0) + 1;   // 옮긴 칸이 같은 틀끼리 센다. 한데 세면 평면을 옮긴 틀만 몰린다
    seen[k] = nth;
    const l = c === plain || nth > PER ? null : grow(dupe(c));
    if (l && better(l, look)) { win = c; look = l; }
  });
  return { win: win, look: look };
}

/**
 * 고른 틀(plain)과 다른 틀에서 주 그림을 키워 보고 나은 것을 준다. 고른 틀에서 못 키우거나 막대로 정했으면 고른 틀이다.
 * 키우면 치수 글자가 안 읽히는데 고르게 놓으면 읽히면 키우지 않는다. '고르게' 스타일은 틀을 그대로 두고 미리보기와 막대만 이긴 틀에서 가져온다.
 */
function heroPick(plain: Scored, inp: Inputs, o: LayoutOptions, kit: HeroKit, ref: Scored | null): Scored {
  const first = refine(dupe(plain), inp, o, kit, ref), look = lookOf(first, inp), quick = { ...o, quick: true };
  if (!look || (o.heroSize ?? 0) > 0) { return first; }
  const best = bestToGrow(plain, look, function (r) { return lookOf(refine(r, inp, quick, kit, ref), inp); }, kit.cands[plain.template]);
  const moved = best.win !== plain, top = moved ? refine(dupe(best.win), inp, o, kit, ref) : first;   // 이긴 틀만 막대의 범위까지 다시 잰다
  if (!readable(best.look) && readable(ref || plain)) { return { ...dupe(plain), alt: null, size: top.size }; }
  return o.hero === false && moved ? { ...dupe(plain), alt: top.alt, size: top.size } : top;
}

/**
 * 놓을 틀을 정한다. 주 그림을 키우면 원래 틀(plain)이고, 키우지 않으면 빈자리를 덜 남기는 틀(filled)이다.
 * 미리보기(`alt`)는 두 스타일로 실제로 놓일 모습이고, 막대(`size`)의 100% 는 고르게 놓일 주 그림의 높이다.
 */
export function choose(plain: Scored | null, filled: Scored | null, inp: Inputs, o: LayoutOptions, kit: HeroKit): Scored | null {
  const ref = filled !== plain ? filled : null;
  if (!plain) { return ref && evenOut(ref, inp, o, kit); }
  const r = heroPick(plain, inp, o, kit, ref);
  if (!ref) { return r; }
  if (r.hero) { r.alt = { style: 'even', slots: ref.slots, mainPct: ref.mainPct }; return r; }
  const f = evenOut(ref, inp, o, kit);
  return f.hero ? r : Object.assign(f, { alt: r.alt, size: r.size });
}

/** 빈자리를 채운 틀은 이미 견주었으니 그대로 쓰고, 상세를 두 줄로 접은 틀은 한 번 키워 본다. */
function evenOut(filled: Scored, inp: Inputs, o: LayoutOptions, kit: HeroKit): Scored { return filled.fillKeys ? filled : refine(filled, inp, o, kit); }

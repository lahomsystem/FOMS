/**
 * 시트를 칸 배치 계획으로 바꾸고, 고른 틀을 시트에 붙이고, 시트를 나눌 묶음을 고른다. 화면은 건드리지 않고 시트만 고친다.
 * 배치가 비켜 갈 자리(장애물)는 고정된 그림과 칸 머리 위 글자, 그리고 종이 칸에 걸친 그림 밖 글자 · 도형 · 펜이다. 그림 안에 적은
 * 치수 메모는 그림을 따라 옮기므로 넣지 않는다. 넣으면 칸이 잘게 쪼개진다.
 */
import type { Box, ImageObject, Point, Sheet, SheetForm, SheetObject, TextObject } from '../core/types';
import { groups, type LayoutPicture } from '../part/layout-groups';
import { compute } from './layout';
import { AREA } from './layout-base';
import { detectKind, group, letters, moved, parseGuess, parsePins, role, textBox } from './slots';
import type { BaseSizes, BigUnit, Draft, Grouped, LayoutInput, LayoutOptions, Layouts, Move, NamedSize, Obstacle, Percents, Pic, Plan, PlanContext,
  Template, V2Settings } from './types';

/** 지난 셈. 빈자리까지 채워 보면 한 번에 0.1초 넘게 걸리는데 화면은 고르기 · 확대 · 저장 때마다 다시 그린다. 답은 읽기만 한다. */
let memo: { key: string; out: Layouts } | null = null;
const ORDER_BOX: Obstacle = { x: 1064, y: 40, w: 376, h: 200, corner: true }; // 발주 리스트 칸(366×190)과 여백 10

function layout(input: LayoutInput, opts: LayoutOptions): Layouts {
  const key = JSON.stringify([input, opts]);
  if (!memo || key !== memo.key) { memo = { key: key, out: compute(input, opts) }; }
  return memo.out;
}

function settingsOf(s: Partial<V2Settings>): V2Settings {
  return { lowToUnsorted: s.lowToUnsorted !== false, photoFirst: s.photoFirst !== false,
    sameScale: s.sameScale !== false, lockMoved: s.lockMoved !== false };
}

function groupOf(objects: SheetObject[], form: Partial<SheetForm>, set: V2Settings, kitchen: boolean): Grouped {
  return group(objects, { lowToUnsorted: set.lowToUnsorted, lockMoved: set.lockMoved, kitchen: kitchen,
    guess: parseGuess(form.v2_ai), pins: parsePins(form.v2_pin) });
}

/** 배치할 그림의 원본 크기 · 글자 높이 · 차례. 마법사가 모르는 그림은 지금 크기로 본다. */
function pictureOf(o: ImageObject, it: LayoutPicture | undefined): LayoutPicture & Pic {
  return { id: o.id, nw: (it && it.nw) || o.w, nh: (it && it.nh) || o.h, tx: (it && it.tx) || 0, order: (it && it.order) || 0 };
}

function bare({ id, nw, nh, tx }: Pic): Pic { return { id: id, nw: nw, nh: nh, tx: tx }; }

function boxed(o: TextObject): NamedSize { const b = textBox(o); return { id: o.id, w: b.w, h: b.h }; }

/** 배치할 그림을 칸마다 나누고, 큰 그림은 내부와 도어를 짝짓는다. 짝이 있어 큰 그림으로 올린 상세는 상세 칸에서 뺀다. */
function picturesOf(g: Grouped, items: Plan['items'], kitchen: boolean): Pick<LayoutInput, 'photo' | 'detail' | 'plan' | 'unsorted' | 'units'> {
  const free = function (list: ImageObject[]): (LayoutPicture & Pic)[] {
    return list.filter(function (o) { return !g.fixed[o.id]; }).map(function (o) { return pictureOf(o, items[o.id]); });
  };
  // 짐작으로 칸에 놓은 그림은 짐작한 이름표로 짝을 찾는다. 미분류로 두면 짝이 없는 그림이 된다
  const paired = groups(free(g.main.concat(g.iso, g.detail)).map(function (it) { return { ...it, label: g.lay[it.id] }; })).units;
  const units = paired.map(function (u): BigUnit { return { slot: kitchen && u.kind === 'iso' ? 'iso' : 'main', members: u.members.map(bare) }; });
  const big = new Set(units.flatMap(function (u) { return u.members; }).map(function (m) { return m.id; }));
  return { photo: free(g.photo).map(bare), detail: free(g.detail).filter(function (it) { return !big.has(it.id); }).map(bare),
    plan: free(g.plan).map(bare), unsorted: free(g.unsorted).map(bare), units: units };
}

/** 배치할 칸 머리 위 글자. */
function textsOf(g: Grouped): Pick<LayoutInput, 'bom' | 'notes' | 'stamp'> {
  const isLoose = function (o: TextObject): boolean { return !g.stay[o.id]; };
  return { bom: g.bom.filter(isLoose).map(boxed), notes: g.notes.filter(isLoose).map(boxed), stamp: g.stamp && isLoose(g.stamp) ? boxed(g.stamp) : null };
}

/** 고정되어 그 자리에 남는 그림과 칸 머리 위 글자. */
function keptOf(g: Grouped, imgs: ImageObject[]): SheetObject[] {
  const texts = g.bom.concat(g.notes, g.stamp ? [g.stamp] : []);
  return [...imgs.filter(function (o) { return g.fixed[o.id]; }), ...texts.filter(function (o) { return g.stay[o.id]; })];
}

function picked(value: string | undefined): Template | '' { return value === 'band' || value === 'column' ? value : ''; }

/** 시트의 배치 계획을 세운다. 시트는 고치지 않는다. */
export function build(sheet: Sheet, ctx: PlanContext): Plan {
  const form = sheet.form, set = settingsOf(ctx.settings), kindAuto = detectKind(ctx.productText);
  const kind = form.v2_kind || kindAuto, kitchen = kind === 'kitchen', g = groupOf(sheet.objects, form, set, kitchen);
  const imgs = [g.photo, g.main, g.iso, g.detail, g.plan, g.unsorted].flat(), items: Plan['items'] = {};
  if (imgs.length) { ctx.items(imgs).forEach(function (it) { items[it.id] = it; }); }
  const base: BaseSizes = imgs.length ? ctx.baseline(imgs) : {}, stay = staying(g, imgs);
  const input: LayoutInput = {
    ...picturesOf(g, items, kitchen), ...textsOf(g), base: base,
    obstacles: [...keptOf(g, imgs), ...stay].map(stayBox).concat(form.order_list_on === '1' ? [ORDER_BOX] : [])
  };
  const pick = picked(form.v2_pick), style = form.v2_style === 'even' ? 'even' : 'hero', laid = picked(form.v2_layout) !== '';
  const out = layout(input, { sameScale: set.sameScale, photoFirst: set.photoFirst, hero: style === 'hero',
    heroSize: parseInt(form.v2_hero_size || '', 10) || 0, prefer: pick });
  return { g: g, kind: kind, kindAuto: kindAuto, kitchen: kitchen, letters: letters(g, kitchen, laid), input: input,
    out: out, base: base, settings: set, laid: laid,
    template: form.v2_layout || '', pick: pick, style: style, items: items, stay: stay.length };
}

/** 배치가 놓은 자리에 그대로 있어, 안에 적은 메모를 데리고 다니는 그림인가. */
function carries(o: ImageObject): boolean { return !!(o.part && o.part.arr) && !moved(o) && !o.locked; }

/** 다시 배치해도 그 자리에 남는 그림 밖 글자 · 도형 · 펜 중 종이 칸에 걸친 것 — 잠긴 것과, 그림을 따라가지 않는 것.
    칸 밖(아래 띠 · 여백)은 상관없어 뺀다. */
function staying(g: Grouped, imgs: ImageObject[]): SheetObject[] {
  const hosts = imgs.filter(function (o) { return !g.fixed[o.id] && carries(o); });
  return g.free.filter(function (o) {
    const b = stayBox(o), cx = b.x + b.w / 2, cy = b.y + b.h / 2;
    if (!(b.x < AREA.x1 && AREA.x0 < b.x + b.w && b.y < AREA.y1 && AREA.y0 < b.y + b.h)) { return false; }
    return !(!o.locked && role(o) === 'free' && hosts.some(function (h) { return inside(cx, cy, h); }));   // apply 와 같은 판정
  });
}

/** 지금 크기의 비율. 기준이 없으면 원본에 견준다. 사진도 넣는다(화면이 뺀다). */
export function nowPct(plan: Plan, sheet: Sheet): Percents {
  const out: Percents = {}, base = plan.base, hasBase = Object.keys(base).length > 0;
  sheet.objects.forEach(function (o) {
    if (o.type !== 'image') { return; }
    const full = hasBase ? base[o.id]?.h : plan.items[o.id]?.nh;
    if (full && full > 0) { out[o.id] = o.h / full; }
  });
  return out;
}

/** 감싸는 상자(스테이지 좌표) — 글자 = textBox, 펜 · 선 = 점들, 그림 · 네모 = (x, y)를 축으로 돌린 모양. */
export function stayBox(o: SheetObject): Box {
  if (o.type === 'text') { return textBox(o); }
  let xs: number[] = [], ys: number[] = [];
  if (o.points && o.points.length >= 2) {
    const even = o.points.slice(0, o.points.length - o.points.length % 2);
    xs = even.filter(function (_, i) { return i % 2 === 0; });
    ys = even.filter(function (_, i) { return i % 2 === 1; });
  } else {
    const r = (o.type === 'ellipse' ? 0 : (o.rotation || 0)) * Math.PI / 180, c = Math.cos(r), s = Math.sin(r), w = o.w || 0, h = o.h || 0;
    xs = [0, w * c, -h * s, w * c - h * s].map(function (v) { return (o.x || 0) + v; });
    ys = [0, w * s, h * c, w * s + h * c].map(function (v) { return (o.y || 0) + v; });
  }
  const x0 = Math.min.apply(null, xs), y0 = Math.min.apply(null, ys);
  return { x: x0, y: y0, w: Math.max.apply(null, xs) - x0, h: Math.max.apply(null, ys) - y0 };
}

function inside(px: number, py: number, r: Box): boolean { return px >= r.x && px <= r.x + r.w && py >= r.y && py <= r.y + r.h; }

function freeCenter(o: SheetObject): Point { const b = stayBox(o); return { x: b.x + b.w / 2, y: b.y + b.h / 2 }; }

/** 그림이 from 에서 to 로 옮겨 갈 때 그 안의 것을 함께 옮기고 늘린다. 글자 크기는 바꾸지 않는다. */
function follow(o: SheetObject, from: Box, to: Box): void {
  const sx = from.w > 0 ? to.w / from.w : 1, sy = from.h > 0 ? to.h / from.h : 1;
  function X(v: number): number { return Math.round(to.x + (v - from.x) * sx); }
  function Y(v: number): number { return Math.round(to.y + (v - from.y) * sy); }
  if (o.points && o.points.length) {
    o.points = o.points.map(function (v, i) { return i % 2 ? Y(v) : X(v); });
    return;
  }
  o.x = X(o.x || 0);
  o.y = Y(o.y || 0);
  if (o.type === 'rect' || o.type === 'ellipse') { stretch(o, sx, sy); }
}

function stretch(o: { w: number; h: number }, sx: number, sy: number): void {
  if (!(o.w > 0 && o.h > 0)) { return; }
  o.w = Math.max(1, Math.round(o.w * sx));
  o.h = Math.max(1, Math.round(o.h * sy));
}

/** 옮겨 갈 그림의 지금 자리와 새 자리. */
interface Carrier { from: Box; to: Move }

/** 그 점을 품은 그림. 겹쳐 있으면 가장 작은 것이다. */
function hostAt(carriers: Carrier[], { x, y }: Point): Carrier | null {
  let host: Carrier | null = null;
  for (const k of carriers) {
    if (inside(x, y, k.from) && (!host || k.from.w * k.from.h < host.from.w * host.from.h)) { host = k; }
  }
  return host;
}

/**
 * 고른 틀을 시트에 붙이고, 옮긴 것의 수를 준다. 그림에는 놓은 자리(`part.arr`)를 남겨 나중에 사람이 옮겼는지 가린다.
 * 배치 자리에 그대로 있던 그림은 그 안의 메모를 데려간다. 새로 올린 그림은 우연히 메모 위에 놓였을 수 있어 데려가지 않는다.
 */
export function apply(sheet: Sheet, res: Draft, opts?: { template?: Template }): number {
  const byId = new Map(sheet.objects.map(function (o) { return [o.id, o]; })), carriers: Carrier[] = [];
  let n = 0;
  res.moves.forEach(function (m) {
    const o = byId.get(m.id);
    if (o && o.type === 'image' && carries(o)) { carriers.push({ from: { x: o.x, y: o.y, w: o.w, h: o.h }, to: m }); }
  });
  if (carriers.length) {
    sheet.objects.forEach(function (o) {
      if (o.locked || role(o) !== 'free') { return; }
      const host = hostAt(carriers, freeCenter(o));
      if (host) { follow(o, host.from, host.to); n += 1; }
    });
  }
  res.moves.forEach(function (m) {
    const o = byId.get(m.id);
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
  sheet.form.v2_layout = (opts && opts.template) || res.template;
  return n;
}

/** 틀을 붙이면 바뀌는 것. `n` 은 자리나 크기가 바뀌는 그림 수, `any` 는 틀 이름까지 무엇이든 바뀌는지다. */
export function diff(sheet: Sheet, res: Draft, template: Template | '' | undefined): { n: number; any: boolean } {
  const byId = new Map(sheet.objects.map(function (o) { return [o.id, o]; }));
  let n = 0, changed = sheet.form.v2_layout !== (template || res.template);
  res.moves.forEach(function (m) {
    const o = byId.get(m.id), img = !!o && o.type === 'image';
    if (!o || (o.x === m.x && o.y === m.y && (!img || (o.w === m.w && o.h === m.h)))) { return; }
    changed = true;
    if (img) { n += 1; }
  });
  return { n: n, any: changed };
}

/** 지금 틀로 다시 놓으면 가장 작은 그림의 비율 — 고정 그림은 지금 크기 그대로 친다(사진 · 기타 그림은 뺀다). pct = nowPct 결과. */
export function afterPct(plan: Plan | null, pct: Percents): number | null {
  const res = plan && plan.out.best ? plan.out[plan.out.best] : null;
  if (!plan || !res) { return null; }
  const g = plan.g;
  let low = res.minPct;
  Object.keys(g.fixed).forEach(function (id) {
    const p = pct[id] ?? 0, skip = g.labels[id] === '사진' || g.unsorted.some(function (o) { return o.id === id; });
    if (p > 0 && !skip && (low == null || p < low)) { low = p; }
  });
  return low;
}

/** 시트 2장으로 나눌 그림 묶음 — 큰 그림 짝 · 상세 · 평면을 원본 넓이로 반씩(짝은 가르지 않는다).
    [새 시트로 옮길 id 배열] 하나를 돌려준다(못 나누면 null). 사진 · 자재표 · 특이 사항은 이 시트에 남는다. */
export function splitGroups({ input }: Pick<Plan, 'input'>): [string[]] | null {
  const blocks = input.units.map(function (u) { return u.members; }).concat(input.detail.concat(input.plan).map(function (it) { return [it]; }))
    .map(function (pics) {
      return { ids: pics.map(function (m) { return m.id; }), area: pics.reduce(function (s, m) { return s + m.nw * m.nh; }, 0) };
    });
  if (blocks.length < 2) { return null; }
  const total = blocks.reduce(function (s, b) { return s + b.area; }, 0);
  let acc = 0, away: string[] = [];
  blocks.forEach(function (b, i) {
    if (i === 0 || acc + b.area / 2 <= total / 2) { acc += b.area; return; }
    away = away.concat(b.ids);
  });
  return away.length ? [away] : null;
}

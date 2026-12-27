/**
 * 그림을 종류에 맞춰 시트에 놓는 셈. 화면은 건드리지 않고, 같은 것을 넣으면 늘 같은 답이 나온다.
 * 큰 그림은 모두 같은 배율로 줄에 놓는다. 그래야 폭 1000 모듈과 500 모듈이 실제처럼 두 배로 보인다. 줄에 못 들어간 묶음은
 * 같은 배율로 남은 칸에 놓고, 이어서 입체 · 평면 · 서랍과 부품 · 사진을 남은 칸에 넣는다.
 * 여러 틀을 재 보고 점수가 가장 좋은 것을 고른다. 치수 글자나 현장 사진이 하한보다 작아지는 틀은 고르지 않는다.
 * 그런 틀밖에 없으면 `crowded` 로 알리고 글자가 가장 큰 틀을 준다. 시트를 나누는 셈은 `split.ts` 에 있다.
 */
import type { Box } from '../core/types';
import { block, context, GAP, isLow, MAX_UP, textPx, type Context, type Frame, type LayoutOptions } from './layout-context';
import { fillRest } from './layout-fill';
import { groups, unitH, type Guess, type Item, type LayoutPicture, type Unit } from './layout-groups';
import { maxScale, shelves, type Area, type Placed, type Shelves } from './pack';

const STEPS = 8; // 줄에 다 들어가는 가장 큰 배율에서 0.93배씩 줄여 보는 횟수
const MAX_TRY = 22; // 한 후보 틀에서 재 보는 배율 수 상한
const WIDTHS = [1, 0.72, 0.55]; // 큰 그림 줄을 칸 폭의 이만큼까지만 — 좁히면 줄이 늘고 오른쪽에 평면·입체 자리가 생긴다

/** 다 못 지킨 까닭. 'text' 글자가 작다 · 'photo' 글자는 되는데 현장 사진이 작다. */
type Why = '' | 'text' | 'photo';

/** 고른 틀. */
interface Choice {
  /** 놓은 순서대로. */
  placed: Placed[];
  scale: number;
  /** 큰 그림 줄의 높이. */
  mainH: number;
  /** 가장 작은 치수 글자(px). 글자를 모르면 null. */
  minText: number | null;
}

export interface Arranged extends Choice {
  /** 글자나 사진을 지키지 못했다. */
  crowded: boolean;
  guess: Guess;
  /** `probe` 로 물어 지키는 틀이 없을 때는 이 아래 두 칸이 없다. */
  why?: Why;
  /** 가장 작은 현장 사진의 높이(px). */
  photo?: number | null;
}

/** 놓은 결과에서 잰 것. 덮은 넓이 · 가장 작은 글자 · 평면의 높이(줄 높이의 몇 배). */
interface Seen { cover: number; minText: number; planR: number }

/** 줄을 놓을 칸. 칸 폭의 W 만큼만 쓴다. */
function rowArea(area: Area, W: number): Area {
  return W < 1 ? { x0: area.x0, y0: area.y0, x1: Math.round(area.x0 + (area.x1 - area.x0) * W), y1: area.y1 } : area;
}

function flat(units: Unit[]): Item[] { return units.flatMap(function (u) { return u.members; }); }

function measure(ctx: Context, placed: Placed[], mainH: number): Seen {
  const seen = { cover: 0, minText: Infinity, planR: 1 };
  placed.forEach(function (p) {
    const it = ctx.byId[p.id]!;
    seen.cover += p.w * p.h;
    seen.minText = Math.min(seen.minText, textPx(it, p.h / it.nh));
    if (it.kind === 'plan') { seen.planR = Math.min(seen.planR, p.h / mainH); }
  });
  return seen;
}

/** 틀 점수. 글자를 지킬 때는 채운 넓이 + 큰 그림 줄 높이 − 가장 큰 빈 칸 + 평면 크기 + 가장 작은 글자(9.5px 까지), 못 지킬 때는 가장 작은 글자. */
function scoreOf(ctx: Context, { cover, minText, planR }: Seen, free: Box[], mainH: number, strict: boolean): number {
  if (!strict) { return (minText === Infinity ? mainH / 20 : minText) + 0.01 * cover / ctx.usable; }
  const hole = free.reduce(function (top, f) { return Math.max(top, f.w * f.h); }, 0);
  const good = minText === Infinity ? 1 : Math.max(0, Math.min(1, (minText - ctx.minText) / (ctx.good - ctx.minText)));
  return (cover - 0.5 * hole) / ctx.usable + 0.6 * mainH / (ctx.area.y1 - ctx.area.y0) + 0.1 * Math.min(1, planR / 0.8) + 0.2 * good;
}

/** 가장 작은 글자를 소수 한 자리까지. 글자를 하나도 모르면 null. */
function shownText(minText: number): number | null { return minText === Infinity ? null : Math.round(minText * 10) / 10; }

/** 줄에 둘 그림이 없을 때. */
const NO_ROWS: Shelves<Unit> = { placed: [], rowH: 0, bottom: 0, bands: [], rest: [] };

/** 배율 s · 시작 y · 줄 폭 W 로 줄을 놓고 남은 칸을 채운다. strict 면 글자 하한을 지키는 크기만 쓴다. 실패하면 null. */
function evaluate(ctx: Context, cfg: Frame, s: number, y0: number, W: number, strict: boolean): (Choice & { score: number }) | null {
  const sh: Shelves<Unit> | null = cfg.rows.length ? shelves(cfg.rows, s, rowArea(ctx.area, W), ctx.blocks, y0, GAP, true) : NO_ROWS;
  if (!sh) { return null; }
  const rowH = sh.placed.reduce(function (top, p) { return Math.max(top, p.h); }, 0);
  const mainH = rowH || Math.max(1, Math.round(s * ctx.tallest));
  const got = fillRest(ctx, cfg, sh, mainH, s, strict);
  if (!got || (strict && isLow(ctx, mainH))) { return null; }
  const placed = sh.placed.concat(got.placed), seen = measure(ctx, placed, mainH);
  return { placed: placed, scale: s, mainH: mainH, minText: shownText(seen.minText), score: scoreOf(ctx, seen, got.free, mainH, strict) };
}

/** 재 볼 배율(큰 것부터): 줄에 다 들어가는 가장 큰 배율에서 0.93배씩 + 그보다 크게(뒤쪽 묶음은 빈 칸으로) 첫 묶음이 들어가는 배율부터. */
function scales(ctx: Context, cfg: Frame, y0: number, W: number, lo: number, strict: boolean): number[] {
  const area = ctx.area, ra = rowArea(area, W), rows = flat(cfg.rows), out: number[] = [];
  let hi = Math.min(MAX_UP, (area.y1 - y0) / (rows.length ? unitH({ members: rows }) : ctx.tallest));
  cfg.rows.forEach(function (u) { hi = Math.min(hi, (ra.x1 - ra.x0) / block(u, 1).w); });
  if (!(hi > 0)) { return out; }
  const all = maxScale(cfg.rows, ra, ctx.blocks, y0, GAP, hi);
  for (let j = 0; all > 0 && j < (strict ? STEPS : STEPS + 4); j++) { out.push(all * Math.pow(0.93, j)); }
  for (let s = hi; s > all * 1.001 && s >= lo && out.length < 2 * MAX_TRY; s *= 0.93) { out.push(s); }
  out.sort(function (a, b) { return b - a; });
  return out.filter(function (v, i) { return v >= lo - 1e-9 && (!i || v < out[i - 1]! * 0.995); }).slice(0, MAX_TRY);
}

/** 틀과 배율을 모두 재 보고 점수가 가장 높은 것. probe 면 처음 되는 것에서 멈춘다. */
function search(ctx: Context, strict: boolean, probe: boolean): Choice | null {
  let best: ReturnType<typeof evaluate> = null;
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
function grid(ctx: Context): Choice | null {
  let f: Box | null = null;
  for (const r of ctx.free0) { if (!f || r.w * r.h > f.w * f.h) { f = r; } }
  const all = flat(ctx.g.units).concat(ctx.g.plan, ctx.g.small, ctx.g.photo), n = all.length;
  if (!f || !n) { return null; }
  const cols = Math.max(1, Math.ceil(Math.sqrt(n * f.w / f.h))), rowsN = Math.ceil(n / cols);
  const cw = Math.floor((f.w - GAP * (cols - 1)) / cols), ch = Math.floor((f.h - GAP * (rowsN - 1)) / rowsN);
  if (cw < 2 || ch < 2) { return null; }
  const { x, y } = f;
  let minText = Infinity;
  const placed = all.map(function (it, i) {
    const sc = Math.min(cw / it.nw, ch / it.nh, MAX_UP);
    minText = Math.min(minText, textPx(it, sc));
    return { id: it.id, x: x + (i % cols) * (cw + GAP), y: y + Math.floor(i / cols) * (ch + GAP),
      w: Math.max(1, Math.floor(it.nw * sc)), h: Math.max(1, Math.floor(it.nh * sc)) };
  });
  return { placed: placed, scale: 0, mainH: ch, minText: shownText(minText) };
}

/** 쓸 틀을 고른다. `why` 가 있으면 글자나 사진을 다 지키지 못한 것이다. */
function choose(ctx: Context, probe: boolean): { best: Choice | null; why: Why } {
  const kept = search(ctx, true, probe);
  if (kept || probe) { return { best: kept, why: '' }; }
  // 사진 하한만 빼면 글자는 지켜지나 — 그러면 그 배치(사진만 작게)를 '그래도 이 시트에' 로 쓴다
  ctx.photoMin = 0;
  const small = search(ctx, true, false);
  return { best: small || search(ctx, false, false) || grid(ctx), why: small ? 'photo' : 'text' };
}

function isRoomy(area: Area | null | undefined): area is Area {
  return !!area && area.x1 - area.x0 > 40 && area.y1 - area.y0 > 40;
}

/** 가장 작은 현장 사진의 높이. 사진이 없으면 null. */
function photoHeight(ctx: Context, placed: Placed[]): number | null {
  const hs = placed.filter(function (p) { return ctx.byId[p.id]!.label === '사진'; }).map(function (p) { return p.h; });
  return hs.length ? Math.min(...hs) : null;
}

/** 그림을 area 안에 놓는다. obstacles 는 띄울 틈까지 넣어 준다. 놓을 것이 없거나 칸이 너무 좁으면 `placed` 가 빈다. */
export function arrange(items: readonly (LayoutPicture | null)[] | null | undefined, area: Area | null | undefined, obstacles: Box[] | null,
  opts: LayoutOptions = {}): Arranged {
  const none: Arranged = { placed: [], scale: 0, mainH: 0, minText: null, crowded: false, guess: {}, why: '', photo: null };
  if (!isRoomy(area)) { return none; }
  const g = groups(items);
  if (!g.all.length) { return none; }
  const ctx = context(g, area, obstacles, opts), { best, why } = choose(ctx, !!opts.probe);
  if (!best) { return opts.probe ? { placed: [], scale: 0, mainH: 0, minText: null, crowded: true, guess: g.guess } : none; }
  const reason = isLow(ctx, best.mainH) ? 'text' : why;
  return { placed: best.placed, scale: Math.round(best.scale * 10000) / 10000, mainH: best.mainH, minText: best.minText,
    crowded: reason !== '', guess: g.guess, why: reason, photo: photoHeight(ctx, best.placed) };
}

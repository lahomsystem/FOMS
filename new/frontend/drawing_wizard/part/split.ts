/**
 * 그림이 많아 치수 글자나 현장 사진을 지킬 수 없을 때 시트를 어떻게 나눌지 셈한다. 화면은 건드리지 않는다.
 * 놓는 순서대로 시트마다 지키며 들어가는 만큼 담고, 뒤에 남은 것 가운데 더 들어가는 것도 담는다.
 */
import type { Box } from '../core/types';
import { arrange } from './layout';
import { groups, type Kind, type LayoutPicture, type Unit } from './layout-groups';
import type { Area } from './pack';

/** 그림을 놓을 시트의 칸. */
export interface SheetRoom { area: Area; obstacles: Box[]; reserve: Box | null }

export interface SplitOptions {
  minText?: number;
  /** 지금 시트까지 넣어 몇 장까지 쓸 수 있는지. */
  maxSheets?: number;
}

/** 시트 한 장에 담긴 수. `n` 은 그림 장수, `front` 는 정면 묶음 수, 나머지는 장수다. */
export type KindCounts = Record<Kind | 'n', number>;

export interface SplitPlan {
  /** 시트마다 담을 그림의 id. 첫 줄은 지금 시트다. */
  sheets: string[][];
  /** 모든 시트가 글자와 사진을 지킨다. */
  ok: boolean;
  counts: KindCounts[];
}

/** 나누지 않고 함께 옮기는 그림. */
interface Piece { kind: Kind; items: LayoutPicture[] }

function fits(list: Piece[], geo: SheetRoom, minText?: number): boolean {
  if (!list.length) { return true; }
  const res = arrange(flat(list), geo.area, geo.obstacles, { reserve: geo.reserve, minText: minText, probe: true });
  return res.placed.length > 0 && !res.crowded;
}

/** 놓는 순서대로 묶음 목록 — 짝은 한 묶음. */
function pieces(items: readonly (LayoutPicture | null)[] | null | undefined): Piece[] {
  const g = groups(items), byId: Record<string, LayoutPicture> = {};
  (items || []).forEach(function (it) { if (it) { byId[it.id] = it; } });
  const single = g.plan.concat(g.small, g.photo).map(function (m): Pick<Unit, 'kind' | 'members'> { return { kind: m.kind, members: [m] }; });
  return [...g.units, ...single].map(function (u) {
    return { kind: u.kind, items: u.members.map(function (m) { return byId[m.id]!; }) };
  });
}

function flat(list: Piece[]): LayoutPicture[] { return list.flatMap(function (p) { return p.items; }); }

function count(list: Piece[]): KindCounts {
  const c: KindCounts = { n: 0, front: 0, iso: 0, other: 0, plan: 0, small: 0, photo: 0 };
  list.forEach(function (p) {
    c.n += p.items.length;
    c[p.kind] += p.kind === 'front' ? 1 : p.items.length;   // 정면은 묶음(모듈) 수, 나머지는 장수
  });
  return c;
}

/** 앞에서부터 몇 묶음까지 한 시트에 들어가는지. 한 묶음도 글자를 못 지키면 0. */
function longestFit(rest: Piece[], geo: SheetRoom, minText?: number): number {
  let lo = 0, hi = rest.length;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (fits(rest.slice(0, mid), geo, minText)) { lo = mid; } else { hi = mid - 1; }
  }
  return lo;
}

/** 뒤쪽 묶음 중 더 들어가는 것을 sheet 에 담고 남은 것을 돌려준다. 정면 모듈은 순서를 지키려고 뺀다. */
function takeMore(sheet: Piece[], rest: Piece[], geo: SheetRoom, minText?: number): Piece[] {
  return rest.filter(function (p) {
    if (p.kind === 'front' || !fits(sheet.concat([p]), geo, minText)) { return true; }
    sheet.push(p);
    return false;
  });
}

/** 시트마다 담을 그림을 정한다. first 는 지금 시트의 칸, next 는 새 시트의 칸이다. */
export function plan(items: readonly (LayoutPicture | null)[] | null | undefined, first: SheetRoom, next: SheetRoom, opts: SplitOptions = {}): SplitPlan {
  const max = Math.max(1, Math.floor(opts.maxSheets || 10)), minText = opts.minText, sheets: Piece[][] = [];
  let rest = pieces(items), ok = true;
  while (rest.length) {
    const geo = sheets.length ? next : first;
    if (sheets.length >= max - 1) {   // 마지막 시트 — 남은 것을 모두
      ok = ok && fits(rest, geo, minText);
      sheets.push(rest);
      break;
    }
    const lo = longestFit(rest, geo, minText);
    if (!lo) { ok = false; }   // 한 묶음도 글자를 못 지킨다 — 그 묶음만 따로(작게라도)
    const sheet = rest.slice(0, lo || 1);
    rest = rest.slice(lo || 1);
    if (ok) { rest = takeMore(sheet, rest, geo, minText); }
    sheets.push(sheet);
  }
  return {
    sheets: sheets.map(function (s) { return flat(s).map(function (it) { return it.id; }); }),
    ok: ok,
    counts: sheets.map(count)
  };
}

/** 시리즈 카드의 막대와 표가 함께 쓰는 합계와 색 표시. */

import { make, withStyle } from '../lib/dom';
import type { Basis, Entry, Family, Model } from './model';

export type Sums = Map<string, number>;

export function swatch(color: string): HTMLElement {
  return withStyle(make('i', 's-pr-sw'), { '--s-pr-c': color });
}

/** 색 묶음마다의 매출. 매출이 없는 묶음도 0 으로 들어 있다. */
export function groupSums(model: Model, sum: Entry, basis: Basis): Sums {
  const sums: Sums = new Map(model.seriesGroups.map((group) => [group.key, 0]));
  for (const [code, cell] of sum.series) {
    const key = model.groupOf(code);
    sums.set(key, (sums.get(key) ?? 0) + cell[basis]);
  }
  return sums;
}

/** 제품군을 모두 더한 색 묶음별 매출. */
export function sumGroups(model: Model, families: readonly Family[], basis: Basis): Sums {
  const total: Sums = new Map(model.seriesGroups.map((group) => [group.key, 0]));
  for (const family of families) {
    for (const [key, value] of groupSums(model, family.sum, basis)) total.set(key, (total.get(key) ?? 0) + value);
  }
  return total;
}

export const addUp = (sums: Sums): number => Array.from(sums.values()).reduce((total, value) => total + value, 0);

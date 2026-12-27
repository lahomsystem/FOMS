/** 공장마다 나눈 창 시험이 함께 쓰는 답. 이름은 모두 지어낸 것이다. */
import { click, ok } from './packing-screen';
import type { Answer, Step } from './packing-screen';

export function group(factory: number, checked = 1, more: object = {}): object {
  return { factory, label: `${factory}공장`, checked, total: 2, can_check: true, made: true, loaded: null, ...more };
}

const ITEMS = [
  { key: 'a', factory: 1, label: '도면 <b>장</b>', qty: 3, checked: true, by_name: '시험직원', at: '2026-05-03T15:04:00+09:00' },
  { key: 'b', factory: 1, label: '철물', qty: 0, checked: false, issue: 'damaged' },
  { key: 'c', factory: 2, label: '서랍', qty: 1, checked: true, by_name: '시험직원', at: '엉터리' },
  { key: 'd', factory: 2, label: '유리', qty: 1, checked: false, issue: 'unknown', by_name: '안보임' },
  { key: 'e', factory: 9, label: '공장 없는 줄', checked: false },
  { key: 'f', factory: 1, label: '손잡이', checked: true, by_name: '때없음' },
];

export function answer(more: object = {}): Answer {
  return ok({
    layout: 'factory', items: ITEMS, groups: [group(1), group(2)], can_check: [1, 2], total: 6, checked_count: 3, legacy_count: 0, departed_at: null, ...more,
  });
}

export const ALL_CHECKED = { groups: [group(1, 2), group(2, 2)] };
export const ONLY_SECOND = { groups: [group(1, 2, { can_check: false }), group(2, 2)], can_check: [2] };
export const LOADED = { at: '2026-05-02T15:30:00+00:00', by_name: '시험직원' };
export const DEPARTED = { departed_at: '2026-05-03T18:20:00+09:00', departed_by_name: '시험직원' };
/** 공장마다 나누지 않은 주문의 답. */
export const LIST = ok({ items: [{ key: 'z', label: '목록', checked: false }] });

export const FORM = '[data-pf-add]';
export const check = (key: string): Step => click(`[data-pf-key="${key}"] input`);
export const issue = (key: string, part: string): Step => click(`[data-pf-key="${key}"] [data-pf-issue${part}]`);
export const load = (factory: number): Step => click(`[data-pf-load="${factory}"]`);

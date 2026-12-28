/** 목록 창 시험이 함께 쓰는 항목. 이름은 모두 지어낸 것이다. */

export const ITEMS = [
  { key: 'a', label: '붙박이장 <b>문짝</b>', qty: 2, checked: true, by_name: '시험직원', at: '2026-05-03T15:04:00+09:00' },
  { key: 'b', label: '서랍 "큰것"', qty: 0, checked: false, issue: 'damaged' },
  { key: 'c', label: '손잡이', checked: true, by_name: '시험직원', at: '엉터리' },
  { key: 'd', label: '유리', checked: false, issue: 'unknown', by_name: '안보임' },
];

export const DONE = [
  { key: 'a', label: '문짝', qty: 1, checked: true, by_name: '시험직원', at: null },
  { key: 'b', label: '서랍', qty: 3, checked: true, issue: 'short' },
];

export const LEAVE = '[data-foms-packing-depart]';
export const ADD = '[data-foms-packing-add]';

/** 집계를 기다리는 중 · 받음 · 받지 못함 · 볼 권한 없음에 따라 보일 것과 감출 것을 나눈다. */

import { find, findAll, setHidden } from '../lib/dom';

export type ViewState = 'loading' | 'ready' | 'error' | 'denied';

/** 칸마다 그 칸이 보이는 때. */
const SHOWN_WHEN: Record<string, readonly ViewState[]> = {
  '[data-settlement-loading]': ['loading'],
  '[data-settlement-error]': ['error'],
  '[data-settlement-denied]': ['denied'],
  '[data-settlement-grid], [data-settlement-analytics-grid]': ['ready'],
  '.s-filterbar, .s-foot, .s-tabs': ['loading', 'ready', 'error'],
};

export function showState(root: HTMLElement, state: ViewState, errorDetail = ''): void {
  for (const [selector, states] of Object.entries(SHOWN_WHEN)) {
    for (const node of findAll(root, selector)) setHidden(node, !states.includes(state));
  }
  const detail = find(root, '[data-settlement-error-detail]');
  if (detail && errorDetail) detail.textContent = errorDetail;
}

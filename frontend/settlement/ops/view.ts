/** 실무 탭의 상태 자리(불러오는 중 · 실패 · 저장 결과)와 거름 칩을 맞춘다. */

import { find, findAll, setHidden, setText } from '../lib/dom';
import type { Filters } from './model';

export type LoadState = 'loading' | 'ready' | 'error';

/** 화면 틀이 내놓은 자리 하나를 이름으로 찾는다. */
export function part(root: HTMLElement, name: string): HTMLElement | null {
  return find(root, `[data-settlement-ops-${name}]`);
}

export function showState(root: HTMLElement, state: LoadState, detail = ''): void {
  setHidden(part(root, 'loading'), state !== 'loading');
  setHidden(part(root, 'error'), state !== 'error');
  setHidden(part(root, 'gridwrap'), state !== 'ready');
  setHidden(part(root, 'kpis'), state === 'error');
  setHidden(part(root, 'aging-panel'), state === 'error');
  root.setAttribute('aria-busy', String(state === 'loading'));
  if (state !== 'ready') {
    setHidden(find(root, '[data-settlement-ops-empty="rows"]'), true);
    part(root, 'foot')?.replaceChildren();
    part(root, 'pager')?.replaceChildren();
  }
  if (state === 'error' && detail) setText(part(root, 'error-detail'), detail);
}

export function showNotice(root: HTMLElement, tone: 'ok' | 'error', title: string, detail: string): void {
  const notice = part(root, 'notice');
  if (!notice) return;
  notice.classList.remove('s-hidden', 's-state--error', 's-state--loading');
  if (tone === 'error') notice.classList.add('s-state--error');
  setText(part(root, 'notice-title'), title);
  setText(part(root, 'notice-detail'), detail);
}

export function clearNotice(root: HTMLElement): void {
  setHidden(part(root, 'notice'), true);
}

/** 지금 거름 값에 맞춰 칩의 눌림 표시를 바꾼다. */
export function syncChips(root: HTMLElement, filters: Filters): void {
  for (const group of findAll(root, '[data-settlement-ops-filter]')) {
    const key = group.getAttribute('data-settlement-ops-filter');
    const active = key === 'channel' ? filters.channel : filters.settlement;
    for (const chip of findAll(group, '[data-settlement-ops-value]')) {
      chip.setAttribute('aria-pressed', String(chip.getAttribute('data-settlement-ops-value') === active));
    }
  }
}

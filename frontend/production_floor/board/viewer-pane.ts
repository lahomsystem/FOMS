/** 도면 판의 칸 단추(전체 도면 · 작업 필요 · 완료). 카드를 보이거나 숨기기만 하고 서버에 묻지 않는다. */

import { attr } from '../lib/dom';

/** 칸이 비었을 때 보일 글. 여기 없는 칸은 화면이 처음에 적어 둔 글을 쓴다. */
const emptyText: Record<string, string> = { done: '완료한 도면이 없어요.' };

/** 작업할 도면을 모은 칸은 보는 사람마다 이름이 달라 단추 글에서 읽는다. */
export function readEmptyText(): void {
  const name = (document.querySelector('[data-pp-view="need"]')?.firstChild?.textContent ?? '').trim();
  emptyText.need = `${name || '작업 중'} 도면이 없어요.`;
}

export const paneOf = (node: Element | null): HTMLElement | null => node && node.closest<HTMLElement>('[data-pp-pane]');

export const cardsOf = (pane: Element): HTMLElement[] => Array.from(pane.querySelectorAll<HTMLElement>('[data-pp-card]'));

function inView(card: Element, view: string): boolean {
  if (view === 'need') return attr(card, 'data-in-need') === '1';
  if (view === 'done') return attr(card, 'data-in-done') === '1';
  return true;
}

function markTabs(pane: Element, view: string): void {
  for (const tab of pane.querySelectorAll('[data-pp-view]')) {
    const on = tab.getAttribute('data-pp-view') === view;
    tab.classList.toggle('is-on', on);
    tab.setAttribute('aria-pressed', String(on));
  }
  const grid = pane.querySelector('[data-pp-grid]');
  grid?.classList.toggle('is-need', view === 'need');
  grid?.classList.toggle('is-done', view === 'done');
}

function showEmpty(pane: Element, view: string, shown: number): void {
  const empty = pane.querySelector<HTMLElement>('[data-pp-empty]');
  if (!empty) return;
  if (!empty.hasAttribute('data-pp-empty-all')) empty.setAttribute('data-pp-empty-all', empty.textContent ?? '');
  empty.textContent = emptyText[view] || empty.getAttribute('data-pp-empty-all');
  empty.hidden = shown > 0;
}

export function applyView(pane: Element | null, picked?: string | null): void {
  if (!pane) return;
  const view = picked || attr(pane, 'data-pp-on') || 'all';
  pane.setAttribute('data-pp-on', view);
  markTabs(pane, view);
  const cards = cardsOf(pane);
  for (const card of cards) card.hidden = !inView(card, view);
  showEmpty(pane, view, cards.filter((card) => !card.hidden).length);
}

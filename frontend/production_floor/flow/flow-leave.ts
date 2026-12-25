/** 담은 카드를 날짜 판에서 빼서 '내 공정'으로 옮긴다. */

import { attr } from '../lib/dom';
import { type Board, hooks, swipe } from '../lib/links';
import { addOne } from './flow-counts';

export const isMine = (card: Element): boolean => attr(card, 'data-state') === 'need' && attr(card, 'data-picked-me') === '1';

/** 크게 보기에만 남아 있고 판에는 보이지 않는 카드. */
export const isAway = (card: Element): boolean => card.hasAttribute('data-pp-away');

export function leave(card: HTMLElement, board: Board): void {
  const pane = board.paneOf(card);
  const left = pane?.querySelector('[data-pp-count="left"], [data-pp-count="all"]');
  if (left) left.textContent = String(Math.max(0, Number(left.textContent || 0) - 1));
  // 크게 보기에서 그날 도면을 넘길 때는 이 장도 나와야 해서, 버리지 않고 판 밖의 숨은 묶음으로 옮긴다.
  if (!swipe()?.leaveTo(card, pane)) card.remove();
  if (pane) board.applyView(pane);
  addOne('mine');
  hooks()?.freshApi?.recolor();
}

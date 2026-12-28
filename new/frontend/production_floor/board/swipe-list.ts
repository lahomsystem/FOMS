/** 크게 보기에서 넘길 장의 차례. 직원이 담아 판에서 빠진 장도 제자리에 끼운다. */

import { attr } from '../lib/dom';
import { type Swipe, board } from '../lib/links';

type Card = HTMLElement;

const placeOf = (card: Card): number => Number(attr(card, 'data-pp-at'));

/** 판에 놓인 차례 그대로 준다. 날짜 띠로 거른 장은 뺀다. */
export function listOf(pane: Element | null): Card[] {
  if (!pane) return [];
  const list = (board()?.cardsOf(pane) ?? []).filter((card) => !card.classList.contains('fpf-off'));
  const away = Array.from(pane.querySelectorAll<Card>('[data-pp-away]')).sort((a, b) => placeOf(a) - placeOf(b));
  for (const card of away) list.splice(Math.min(placeOf(card) || 0, list.length), 0, card);
  return list;
}

/** 지금 보는 손님의 장만 장 번호 차례로 준다. 같은 장이 판에 두 번 있으면 한 번만 넣고, 지금 보는 카드를 앞세운다. */
export const sheetsOf: Swipe['sheets'] = (list, index) => {
  const now = list[index] as Card;
  const seen = new Set([attr(now, 'data-key')]);
  const isNew = (card: Card): boolean => {
    const key = attr(card, 'data-key');
    if (attr(card, 'data-order-id') !== attr(now, 'data-order-id') || seen.has(key)) return false;
    seen.add(key);
    return true;
  };
  return list.map((card, i) => ({ card, i })).filter(({ card, i }) => i === index || isNew(card))
    .sort((a, b) => Number(attr(a.card, 'data-no')) - Number(attr(b.card, 'data-no')));
};

/** 담은 장을 판에서 숨은 묶음으로 옮기고 있던 자리를 적어 둔다. 숨은 묶음이 없는 판이면 거짓이다. */
export function leaveTo(card: Card, pane: Element | null): boolean {
  const box = pane?.querySelector('[data-pp-awaybox]');
  if (!pane || !box) return false;
  card.setAttribute('data-pp-at', String(Math.max(0, listOf(pane).indexOf(card))));
  card.setAttribute('data-pp-away', '');
  card.removeAttribute('data-pp-card');
  box.appendChild(card);
  return true;
}

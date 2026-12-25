/** 검수가 끝난 카드의 [제작 완료] 단추. 서버가 이제 제작 완료할 수 있다고 한 주문의 검수 카드에만 붙는다. */

import { attr, button, el, safeJsonParse } from '../lib/dom';
import { root } from '../lib/home';
import { cards, type FinishOffer } from '../lib/links';
import { partOf } from './crew-view';

const OFFER = 'data-pp-finish';

/** 그 주문의 검수 카드. 도면이 없는 주문의 카드도 센다. */
export const inspectCards = (orderId: string): HTMLElement[] => (
  Array.from(root.querySelectorAll<HTMLElement>('[data-pp-card], [data-pp-away]'))
    .filter((card) => attr(card, 'data-order-id') === orderId && partOf(card) === 'inspect'));

export const offerOf = (card: Element): FinishOffer => safeJsonParse<FinishOffer>(attr(card, OFFER), {});

/** 날짜를 `월/일` 로 짧게 적는다. 날짜 꼴이 아니면 그대로 둔다. */
export function dayLabel(day: string): string {
  const found = /^\d{4}-(\d{2})-(\d{2})/.exec(day);
  return found ? `${Number(found[1])}/${Number(found[2])}` : day;
}

/** 날짜로 나눈 주문의 단추는 그날 몫의 카드에만 붙인다. */
function isForCard(offer: FinishOffer, card: Element): boolean {
  const day = attr(card, 'data-pp-gday');
  return !offer.date || !day || day === offer.date;
}

/** 단추를 붙이거나, `offer` 가 없으면 뗀다. */
export function setFinish(orderId: number | string, offer: FinishOffer | null): void {
  for (const card of inspectCards(String(orderId))) {
    if (offer && isForCard(offer, card)) card.setAttribute(OFFER, JSON.stringify(offer));
    else card.removeAttribute(OFFER);
    cards()?.render(card);
  }
}

/** 완료 칸을 [완료 취소] [제작 완료] 로 그린다. 되돌릴 수 없는 카드는 취소 자리에 완료 글을 둔다. */
export function drawFinishRow(card: Element, box: Element, canUndo: boolean, word: string, label: string): boolean {
  const finish = button('fph-qr__done pp-act pp-fin is-pair', offerOf(card).run || '제작 완료', 'finish');
  const pair = el('div', `pp-two is-mine pp-mkdone${canUndo ? ' pp-only-done' : ''}`);
  if (canUndo) {
    box.appendChild(el('span', 'fph-wi pp-act pp-st-done pp-not-done', word));
    pair.append(button('foms-prod-home__btn pp-release', `${label} 완료\u00a0취소`, 'undo'), finish);
  } else {
    pair.append(el('span', 'fph-wi pp-act pp-st-done', word), finish);
  }
  box.appendChild(pair);
  return true;
}

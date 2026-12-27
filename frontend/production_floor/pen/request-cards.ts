/** 수정 요청을 보낸 도면의 카드를 바로 '도면 고치는 중'으로 바꾼다. */

import { paintUnseen } from '../board/parts-counts';
import { attr, safeJsonParse } from '../lib/dom';
import { cfg, root } from '../lib/home';
import { cards } from '../lib/links';
import type { RequestSheet } from '../lib/pen-links';

type Card = HTMLElement;

/** 카드 단추 자리에 적을 막힌 까닭. */
export interface Block {
  kind: string;
  text: string;
  why: string;
}

const cardsOf = (orderId: string | null): Card[] => (
  Array.from(root.querySelectorAll<Card>('[data-pp-card]')).filter((card) => attr(card, 'data-order-id') === String(orderId)));

/** [남은 N장 모두 기본]에서 막힌 한 장을 뺀다. 한 장이 남으면 '모두'를 숨긴다. */
function countOutBulk(pane: Element): void {
  for (const count of pane.querySelectorAll('[data-pp-act="bulk"] [data-pp-count="unseen"]')) {
    const left = Math.max(0, Number(count.textContent) - 1);
    count.textContent = String(left);
    const bulk = count.closest('[data-pp-act="bulk"]') as HTMLElement;
    if (!left) bulk.hidden = true;
    const all = bulk.querySelector<HTMLElement>('[data-pp-all]');
    if (all) all.hidden = left === 1;
  }
}

function blockCard(card: Card, { kind, text, why }: Block): void {
  const wasUnseen = attr(card, 'data-state') === 'none' && !attr(card, 'data-pp-block');
  card.setAttribute('data-pp-block', kind);
  card.setAttribute('data-pp-block-text', text);
  card.setAttribute('data-pp-block-why', why);
  cards()?.render(card);
  const pane = card.closest('[data-pp-pane]');
  if (!wasUnseen || !pane) return;
  countOutBulk(pane);
  paintUnseen(pane, -1, cfg.basic ? cfg.basic.unseen : '안 본 도면');
}

export function blockCards(orderId: string | null, keys: string[], block: Block): void {
  for (const card of cardsOf(orderId)) if (keys.includes(attr(card, 'data-key'))) blockCard(card, block);
}

/** 보낸 도면을 같은 주문의 다른 카드에서도 고르지 못하게 한다. 제 도면이 빠진 카드에서는 요청 단추가 사라진다. */
export function removeSent(orderId: string | null, numbers: RequestSheet['no'][]): void {
  for (const card of cardsOf(orderId)) {
    const mark = card.querySelector<HTMLElement>('[data-pp-req]');
    if (!mark) continue;
    const left = safeJsonParse<RequestSheet[]>(mark.getAttribute('data-pp-req-opts'), []).filter(({ no }) => !numbers.includes(no));
    mark.setAttribute('data-pp-req-opts', JSON.stringify(left));
    if (!left.some(({ no }) => String(no) === attr(card, 'data-no'))) mark.hidden = true;
  }
}

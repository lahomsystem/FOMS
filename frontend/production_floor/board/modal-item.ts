/** 확인 창 목록의 한 줄. 어느 도면이 어떻게 바뀌는지 카드에 적힌 글로 보여 준다. */

import { attr, el } from '../lib/dom';
import { raw } from '../lib/words';

type Card = HTMLElement;

const textIn = (card: Card, selector: string): string => card.querySelector(selector)?.textContent || '';

export const customerOf = (card: Card): string => textIn(card, '.fph-dr__nm b');

function picture(card: Card): HTMLElement {
  const box = el('div', 'pp-mimg');
  const thumb = card.querySelector<HTMLImageElement>('.pp-thumb');
  if (!thumb) {
    box.append(el('b', '', textIn(card, '.pp-file b, .pp-none') || '파일'));
  } else if (thumb.hidden) {
    box.append(el('span', 'pp-broken', '그림을 못 불러왔어요'));
  } else {
    const copy = thumb.cloneNode(false) as HTMLImageElement;
    copy.loading = 'eager';
    copy.decoding = 'sync';
    box.append(copy);
  }
  return box;
}

function heading(card: Card): HTMLElement {
  const head = el('div', 'foms-prod-change-modal__item-head');
  const customer = raw(el('span', 'foms-prod-change-modal__item-customer', `${customerOf(card)} `));
  customer.append(el('small', '', `#${attr(card, 'data-order-id')}`));
  const sheet = textIn(card, '.pp-no') || `도면 ${attr(card, 'data-no')}/${attr(card, 'data-of')}`;
  head.append(customer, el('span', 'foms-prod-change-modal__item-id', sheet));
  return head;
}

/** `line` 이 비었으면 바뀔 모습을 적는 띠를 숨긴다. */
export function listItem(card: Card, line: string | undefined, tone?: string): HTMLLIElement {
  const item = el('li', 'foms-prod-change-modal__item pp-mitem');
  const body = el('div', 'foms-prod-change-modal__item-body');
  const change = el('div', `foms-prod-change-modal__alert pp-al--${tone}`);
  change.append(el('span', 'foms-prod-change-modal__alert-label', line));
  change.hidden = !line;
  body.append(heading(card), raw(el('span', 'foms-prod-change-modal__alert-detail', textIn(card, '.pp-item'))), change);
  item.append(picture(card), body);
  return item;
}

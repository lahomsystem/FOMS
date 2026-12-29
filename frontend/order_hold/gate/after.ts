/** 보류 창에서 저장한 뒤 화면을 맞춘다. */
import type { Asker } from '../dialog/open';
import { toast } from '../lib/toast';
import { settleSlot, shownOrder } from '../order/slot';
import { reloadAfter } from './ask';

/** `button` 으로 연 창의 뒷일. '내 할 일'처럼 목록만 다시 받는 창에서 눌렀으면 화면을 새로 읽지 않고 저장했다고만 알린다. */
export function settleAfter(button: HTMLElement): Asker['onSaved'] {
  if (!button.hasAttribute('data-hold-keeps-page')) return reloadAfter;
  return (order, words, before) => {
    if (shownOrder()?.order_id === order.order_id) settleSlot(order, words, before);
    else toast(words);
    document.dispatchEvent(new CustomEvent('foms:hold-saved'));
  };
}

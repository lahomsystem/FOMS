/** 주문 화면 맨 위의 보류 자리. 화면을 새로 읽지 않고 이 자리만 바꾸므로 적던 내용이 남는다. */
import { reasonOf } from '../../shell/api';
import { html, NOTHING, setHtml, type Html } from '../../shell/html';
import type { Asker } from '../dialog/open';
import { readHold } from '../lib/server';
import { toast } from '../lib/toast';
import type { OrderHold } from '../lib/types';
import { holdTag, holdText } from '../lib/words';
import { showNewDates } from './dates';
import { followVersion } from './page';

let shown: OrderHold | null = null;

const head = (): HTMLElement | null => document.querySelector<HTMLElement>('[data-hold-order]');

/** 주문 화면에 지금 보이는 보류. 주문 화면이 아니면 null 이다. */
export const shownOrder = (): OrderHold | null => (head() ? shown : null);

export const slotButton = (): HTMLElement | null => head()?.querySelector<HTMLElement>('[data-hold-do]') ?? null;

function button(order: OrderHold): Html {
  const isHeld = order.hold !== null;
  if (isHeld ? !order.can_change : !order.can_hold) return NOTHING;
  const words = isHeld ? '보류 풀기' : '보류';
  return html`<button type="button" class="hd-t${isHeld ? '' : ' hd-t--q'}" data-hold-do="${isHeld ? 'free' : 'hold'}" data-order-id="${order.order_id}" aria-label="${order.customer_name} 주문 ${words}">${words}</button>`;
}

function put(selector: string, content: Html): void {
  const place = document.querySelector<HTMLElement>(selector);
  if (!place) return;
  setHtml(place, content);
  place.hidden = !content.text;
}

export function drawSlot(order: OrderHold): void {
  shown = order;
  put('[data-hold-mark]', order.hold ? holdTag(order.hold) : NOTHING);
  put('[data-hold-now]', order.hold ? holdText(order.hold) : NOTHING);
  put('[data-hold-button]', button(order));
}

/** 보류를 바꾼 뒤 이 자리와 시공일 칸, 저장 번호를 맞춘다. */
export const settleSlot: Asker['onSaved'] = (order, words, before) => {
  const isMoved = shown === null || shown.construction.date !== order.construction.date
    || order.items.some((item) => shown?.items.find((old) => old.ref === item.ref)?.construction_date !== item.construction_date);
  drawSlot(order);
  followVersion(order.order_id, before, order.version);
  toast(words);
  slotButton()?.focus({ preventScroll: true });
  if (isMoved) showNewDates(order.order_id).catch((error: unknown) => toast(reasonOf(error, '시공일을 다시 읽지 못했습니다. 화면을 새로 고쳐 주세요.')));
};

/** 주문 화면이 열릴 때마다 부른다. 못 읽으면 자리를 비워 둔다. */
export async function startSlot(): Promise<void> {
  const place = head();
  if (!place || place.dataset.holdStarted === '1') return;
  place.dataset.holdStarted = '1';
  shown = null;
  const answer = await readHold(Number(place.dataset.holdOrder));
  if (!place.isConnected) return;
  if (answer.ok) drawSlot(answer.order);
  else console.warn('보류를 읽지 못했습니다.', answer.message);
}

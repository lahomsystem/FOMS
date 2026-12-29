/** 시공 완료를 보낸다. 나눠 시공하는 주문이면 오늘 끝낸 제품도 함께 보낸다. */

import { send } from '../../shell/send';
import type { SendResult } from '../../shell/send';
import { failureText, jsonPost, orderUrl } from './save';
import { COMPLETE, refreshGate, showError } from './state';
import { extendVisitBody, isStaleVisit, mountVisitItems, notifyVisit, TOAST_WAIT_MS } from './visit-items';

/** 오늘 끝낸 제품 목록을 서명 칸 아래에 둔다. 그사이 다른 주문을 열었으면 늦게 온 답은 버린다. */
export function showVisitItems(sheet: HTMLElement, orderId: string): void {
  void mountVisitItems(
    sheet,
    () => sheet.querySelector('.foms-cgate-sign'),
    orderId,
    () => sheet.getAttribute('data-order-id') === orderId,
    () => refreshGate(sheet),
  );
}

function setBusy(button: HTMLButtonElement | null, busy: boolean): void {
  if (!button) return;
  button.disabled = busy;
  if (busy) button.setAttribute('data-busy', '1');
  else button.removeAttribute('data-busy');
}

interface Completed {
  data?: unknown;
  /** 보류한 주문이라 물었더니 그냥 닫았다. */
  left_as_is?: boolean;
}

/** 서버가 적은 까닭을 그대로 보인다. 창을 연 뒤 제품이나 기록이 바뀌었으면 목록만 다시 읽고 까닭은 남겨 둔다. */
function showRefusal(sheet: HTMLElement, orderId: string, result: SendResult<Completed>): void {
  showError(sheet, result.data.left_as_is ? '' : failureText(result) || '완료 처리에 실패했습니다.');
  setBusy(sheet.querySelector<HTMLButtonElement>(COMPLETE), false);
  refreshGate(sheet);
  if (isStaleVisit(result.data)) showVisitItems(sheet, orderId);
}

/** 끝나면 창을 닫고 화면을 새로 읽는다. 제품 일부만 끝낸 날은 알림을 읽을 틈을 둔다. */
export async function submitComplete(sheet: HTMLElement, close: () => void): Promise<void> {
  const orderId = sheet.getAttribute('data-order-id');
  if (!orderId) return;
  const note = sheet.querySelector<HTMLTextAreaElement>('[data-foms-cgate-note]')?.value.trim() ?? '';
  setBusy(sheet.querySelector<HTMLButtonElement>(COMPLETE), true);
  showError(sheet, '');
  const body = extendVisitBody(sheet, orderId, { completion_note: note });
  const result = await send<Completed>(orderUrl(orderId, 'construction/complete'), jsonPost(body));
  if (!result.ok) {
    showRefusal(sheet, orderId, result);
    return;
  }
  close();
  const wait = notifyVisit(result.data.data) ? TOAST_WAIT_MS : 0;
  setTimeout(() => window.location.reload(), wait);
}

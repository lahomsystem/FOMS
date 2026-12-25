/**
 * 휴대폰에서 고객에게 이미 보낸 도면의 전달을 취소할 때 먼저 뜨는 경고 창의 단추.
 *
 * [영업에게 먼저 알리기]는 경고 창을 닫은 뒤 공용 긴급 호출 창을 열고, [그래도 취소]는 다시 묻지 않고 취소한다.
 */
import { reasonText } from '../../shell/api';
import { ask } from '../../shell/hub';
import { askServer } from './server';

interface UrgentCall {
  open?(call: { orderId: string; team: string; message: string }): void;
}

const MODAL = '#dwCancelWarnMobileModal';
/** 긴급 호출 창이 받는 글의 길이. */
const MAX_MESSAGE = 500;

/** 경고 창이 닫히기를 기다리는 중인 것. 그사이 또 눌러도 긴급 호출 창은 한 번만 연다. */
const closing = new WeakSet<Element>();

function notify(text: string, tone: 'success' | 'error'): void {
  const show = ask<(text: string, tone: string) => void>('fomsShowToast');
  if (typeof show === 'function') show(text, tone);
  else window.alert(text);
}

function showError(modal: Element, text: string): void {
  const line = modal.querySelector<HTMLElement>('[data-dw-cancel-warn-error]');
  if (!line) {
    notify(text, 'error');
    return;
  }
  line.textContent = text;
  line.hidden = false;
}

function openUrgentCall(orderId: string, message: string): void {
  const urgent = ask<UrgentCall>('fomsUrgentCall');
  if (typeof urgent?.open !== 'function') {
    notify('긴급 호출 창을 열 수 없어요. 화면을 새로고침한 뒤 다시 눌러 주세요.', 'error');
    return;
  }
  urgent.open({ orderId, team: 'SALES', message: message.slice(0, MAX_MESSAGE) });
}

/** 두 창이 겹치지 않게 경고 창이 닫힌 뒤에 긴급 호출 창을 연다. */
function callSalesFirst(modal: Element, button: HTMLButtonElement): void {
  const orderId = modal.getAttribute('data-order-id') || '';
  if (!orderId || closing.has(modal)) return;
  const message = button.getAttribute('data-urgent-message') || '';
  const shown = window.bootstrap?.Modal?.getOrCreateInstance?.(modal);
  if (!shown || !modal.classList.contains('show')) {
    openUrgentCall(orderId, message);
    return;
  }
  closing.add(modal);
  button.disabled = true;
  const hide = (): void => shown.hide();
  // 열리는 중인 창은 닫으라는 말을 듣지 않는다. 다 열린 뒤에 한 번 더 닫는다.
  modal.addEventListener('shown.bs.modal', hide, { once: true });
  modal.addEventListener('hidden.bs.modal', () => {
    modal.removeEventListener('shown.bs.modal', hide);
    closing.delete(modal);
    button.disabled = false;
    openUrgentCall(orderId, message);
  }, { once: true });
  hide();
}

async function cancelAnyway(modal: Element, button: HTMLButtonElement): Promise<void> {
  const orderId = modal.getAttribute('data-order-id');
  if (button.disabled || !orderId) return;
  button.disabled = true;
  const { body, isCut } = await askServer(`/api/orders/${encodeURIComponent(orderId)}/cancel-transfer`, {
    method: 'POST',
    headers: { Accept: 'application/json' },
  });
  if (body?.success) {
    notify(reasonText(body.message) || '전달을 취소했어요.', 'success');
    window.location.href = `/erp/drawing-workbench/${encodeURIComponent(orderId)}?tab=timeline`;
    return;
  }
  showError(modal, isCut || !body ? '전달 취소 중 오류가 났어요. 잠시 뒤 다시 눌러 주세요.' : reasonText(body.message) || '전달 취소에 실패했어요.');
  button.disabled = false;
}

export function startCancelWarn(): void {
  document.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    const modal = target?.closest(MODAL);
    if (!target || !modal) return;
    const urgent = target.closest<HTMLButtonElement>('[data-dw-cancel-warn-urgent]');
    const confirm = target.closest<HTMLButtonElement>('[data-dw-cancel-warn-confirm]');
    if (urgent) callSalesFirst(modal, urgent);
    else if (confirm) void cancelAnyway(modal, confirm);
    else return;
    event.preventDefault();
  });
}

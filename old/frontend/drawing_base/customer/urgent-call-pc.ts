/**
 * 도면 작업실 PC 의 [긴급 호출] 단추와 전달 취소 경고 창.
 *
 * 긴급 호출은 공용 창(window.fomsUrgentCall)을 이 주문으로 연다. 경고 창의 [영업에게 먼저 알리기]는 경고 창을 닫은 뒤 같은 공용 창을 연다.
 */
import { offer } from '../../shell/hub';
import { toast } from '../../shell/shared-scripts';
import { type Refusal, attr, q, show, startOnce, targetOf } from './dom';

declare global {
  interface Window {
    fomsDrawingCancelWarn?: (cancelButton: Element | null) => boolean;
  }
}

/** 다른 화면과 라이브러리가 전역에 둔 이름. 이 파일에서 쓰는 만큼만 적는다. */
const page = window as unknown as {
  fomsUrgentCall?: { open?: (call: { orderId: string; team: string; message: string }) => void };
};

const WARN_ID = 'dwCancelWarnModal';

function openUrgent(opener: Element): void {
  if (typeof page.fomsUrgentCall?.open !== 'function') {
    toast('긴급 호출 창을 열 수 없어요. 화면을 새로고침해 주세요.');
    return;
  }
  page.fomsUrgentCall.open({
    orderId: attr(opener, 'data-order-id') || attr(document.getElementById(WARN_ID), 'data-order-id'),
    team: attr(opener, 'data-urgent-team'),
    message: attr(opener, 'data-urgent-message'),
  });
}

/** 열린 창 위에 창을 겹치지 않는다. 열린 창이 있으면 닫힌 뒤에 연다. */
function handleOpener(opener: Element): void {
  const Modal = window.bootstrap?.Modal;
  const openModal = opener.closest('.modal.show');
  if (!openModal || !Modal?.getOrCreateInstance) {
    openUrgent(opener);
    return;
  }
  openModal.addEventListener('hidden.bs.modal', () => openUrgent(opener), { once: true });
  Modal.getOrCreateInstance(openModal).hide();
}

/** 이 화면 폭에 맞는 경고 글. 한쪽만 실렸으면 그것을 쓴다. */
function warnText(cancelButton: Element | null): string {
  const pc = attr(cancelButton, 'data-customer-sent-text-pc');
  const mobile = attr(cancelButton, 'data-customer-sent-text-mobile');
  return window.matchMedia?.('(max-width: 991.98px)').matches ? mobile || pc : pc || mobile;
}

/** 고객에게 보낸 회차면 경고 창을 열고 참을 준다. 창을 열 수 없으면 거짓이고, 부르는 쪽이 브라우저 확인창으로 묻는다. */
function openCancelWarn(cancelButton: Element | null): boolean {
  const text = warnText(cancelButton);
  const root = document.getElementById(WARN_ID);
  const Modal = window.bootstrap?.Modal;
  if (!text || !root || !Modal?.getOrCreateInstance) return false;
  const line = q(root, '[data-cancel-warn-text]');
  if (line) line.textContent = text;
  show(q(root, '[data-cancel-warn-error]'), '');
  Modal.getOrCreateInstance(root).show();
  return true;
}

/** 경고 창의 [그래도 취소]. 다시 묻지 않고 바로 취소한다. */
async function confirmCancelTransfer(button: HTMLButtonElement): Promise<void> {
  if (button.disabled) return;
  const root = document.getElementById(WARN_ID);
  const orderId = attr(root, 'data-order-id');
  const errorLine = q(root, '[data-cancel-warn-error]');
  button.disabled = true;
  show(errorLine, '');
  try {
    const response = await fetch(`/api/orders/${encodeURIComponent(orderId)}/cancel-transfer`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { Accept: 'application/json' },
    });
    const data = await response.json() as Refusal | null;
    if (data?.success) {
      window.location.href = `/erp/drawing-workbench/${encodeURIComponent(orderId)}?tab=timeline`;
      return;
    }
    show(errorLine, String(data?.message || '전달 취소에 실패했어요'));
  } catch {
    show(errorLine, '전달 취소 중 오류가 났어요. 잠시 뒤 다시 눌러 주세요.');
  }
  button.disabled = false;
}

function onClick(event: Event): void {
  const target = targetOf(event);
  const opener = target?.closest('[data-dw-urgent-call]');
  const cancelButton = target?.closest<HTMLButtonElement>('[data-cancel-transfer-confirm]');
  if (opener) handleOpener(opener);
  else if (cancelButton) void confirmCancelTransfer(cancelButton);
  else return;
  event.preventDefault();
}

export function startUrgentCall(): void {
  startOnce('__FOMS_DRAWING_URGENT_PC_BOUND', () => {
    offer('fomsDrawingCancelWarn', openCancelWarn, { forOldScripts: true });
    document.addEventListener('click', onClick);
  });
}

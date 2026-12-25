/** 단계를 옮기기 전에 까닭을 묻는 창을 열고 닫는다. */
import { hideModal, showModal } from '../../shell/shared-scripts';
import {
  canOverride,
  currentStageFromUi,
  formatFromStages,
  resolveOrderId,
  showError,
  syncModeHint,
} from './rules';
import type { OpenOptions, PendingMove, StageAnswer } from './types';
import { BLOCK_MSG, RANK, resolveDrawingStatus } from './words';

export let pending: PendingMove | null = null;

/** 기다리던 일을 비우고 돌려준다. */
export function takePending(): PendingMove | null {
  const taken = pending;
  pending = null;
  return taken;
}

/** 기다리던 일이 있으면 취소로 친다. */
export function settlePendingCancel(): void {
  const cancelled = takePending();
  if (!cancelled) return;
  try {
    cancelled.options.onCancel?.();
  } catch {
    // 부른 쪽이 뒷정리를 하다 넘어져도 취소는 끝까지 한다
  }
  cancelled.reject(new Error('cancelled'));
}

function pickOrderIds(options: OpenOptions): number[] {
  if (options.orderIds && options.orderIds.length) {
    return options.orderIds.map(Number).filter((id) => id > 0);
  }
  const one = resolveOrderId(options.orderId);
  return one ? [one] : [];
}

function fillBulkHint(count: number): void {
  const hint = document.getElementById('erp-stage-override-bulk-hint');
  if (!hint) return;
  hint.textContent = count > 1 ? '선택한 ' + count + '건을 같은 사유로 일괄 변경합니다.' : '';
  hint.classList.toggle('d-none', count <= 1);
}

/** 앞서 적은 사유와 체크를 지운다. AS 주문도 함께 바꿀지는 여러 건일 때만 고른다. */
function clearAnswers(bulk: boolean): void {
  const reason = document.getElementById('erp-stage-override-reason') as HTMLTextAreaElement | null;
  if (reason) reason.value = '';
  for (const id of ['erp-stage-override-confirm', 'erp-stage-override-include-as']) {
    const box = document.getElementById(id) as HTMLInputElement | null;
    if (box) box.checked = false;
  }
  document.getElementById('erp-stage-override-include-as-row')?.classList.toggle('d-none', !bulk);
}

function noteDrawing(modal: HTMLElement, status: string | null): void {
  modal.setAttribute('data-drawing-known', status === null ? '0' : '1');
  modal.setAttribute('data-drawing-status', status === null ? '' : status);
}

function refuse(text: string, reason: string): Promise<never> {
  window.alert(text);
  return Promise.reject(new Error(reason));
}

/** 창을 연다. 단계를 바꾸면 서버의 답을 주고, 열지 못했거나 취소하면 거절한다. */
export function openModal(given?: OpenOptions | null): Promise<StageAnswer> {
  const options = given || {};
  if (!canOverride()) return refuse(BLOCK_MSG, 'forbidden');
  const orderIds = pickOrderIds(options);
  if (!orderIds.length) {
    return refuse('저장 후 주문번호가 생긴 뒤 단계 강제 변경을 사용할 수 있습니다.', 'no-order');
  }

  const modal = document.getElementById('erpStageOverrideModal');
  const fromEl = document.getElementById('erp-stage-override-from');
  const toEl = document.getElementById('erp-stage-override-to') as HTMLSelectElement | null;
  if (!modal || !fromEl || !toEl) return refuse('단계 강제 변경 UI를 찾을 수 없습니다.', 'no-ui');

  const fromStages = options.fromStages && options.fromStages.length
    ? options.fromStages
    : [String(options.fromStage || currentStageFromUi()).trim()];
  fromEl.textContent = formatFromStages(fromStages);
  fromEl.setAttribute('data-stage-code', String(fromStages[0] || '').trim());
  const to = String(options.toStage || '').trim();
  if (Object.prototype.hasOwnProperty.call(RANK, to)) toEl.value = to;

  const bulk = !!options.bulk || orderIds.length > 1;
  fillBulkHint(orderIds.length);
  clearAnswers(bulk);
  noteDrawing(modal, bulk ? null : resolveDrawingStatus(options, orderIds));
  showError('');
  syncModeHint();

  return new Promise(function (resolve, reject) {
    // 앞서 열어 둔 창이 있으면 취소로 치고 고르는 칸을 되돌린다
    settlePendingCancel();
    pending = { orderIds, bulk, options, resolve, reject };
    if (window.bootstrap?.Modal) {
      showModal(modal);
    } else {
      modal.classList.add('show');
      modal.style.display = 'block';
    }
  });
}

export function closeModal(): void {
  const modal = document.getElementById('erpStageOverrideModal');
  if (!modal) return;
  if (window.bootstrap?.Modal) {
    hideModal(modal);
    return;
  }
  // bootstrap 이 없으면 닫힘 신호도 없다. 성공했을 때 기다리던 일을 이미 비워 두어 따로 치울 것은 없다
  modal.classList.remove('show');
  modal.style.display = 'none';
}

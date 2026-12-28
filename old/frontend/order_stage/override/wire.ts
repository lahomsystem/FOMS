/** 단추와 창을 잇고, 현황 화면이 단계를 바꾸기 전에 까닭을 묻게 한다. */
import { offer } from '../../shell/hub';
import { forgetStages, noteCurrentStage, noteServerStage, watchStageField } from './guard';
import { openModal, settlePendingCancel } from './move';
import {
  canOverride,
  classifyMove,
  confirmForceMove,
  confirmForceMoveBulk,
  forceMoveNotice,
  needsOverride,
  syncModeHint,
} from './rules';
import { submitOverride } from './send';
import type { BulkHandlers, OrderPage, PickedOrder } from './types';
import { BLOCK_MSG, LABELS, RANK, asOverlayKeptText, closeItemsText, drawingWarningText } from './words';

/** 다른 화면이 이 창을 찾는 이름. 옛 스크립트도 같은 이름을 쓴다. */
export const STAGE_OVERRIDE = 'FOMS_STAGE_OVERRIDE';

let wiredModal: HTMLElement | null = null;

/** 요소마다 한 번만 묶는다. 처음 묶었으면 true 다. */
function markBound(element: Element): boolean {
  if (element.getAttribute('data-bound') === '1') return false;
  element.setAttribute('data-bound', '1');
  return true;
}

function listenOnce(id: string, type: string, run: () => void): void {
  const element = document.getElementById(id);
  if (element && markBound(element)) element.addEventListener(type, run);
}

function wireOpenButton(button: Element): void {
  if (!markBound(button)) return;
  if (!canOverride()) {
    button.classList.add('d-none');
    return;
  }
  button.classList.remove('d-none');
  button.addEventListener('click', () => {
    openModal({
      orderId: button.getAttribute('data-order-id') || null,
      drawingStatus: button.getAttribute('data-drawing-status')
    }).catch(() => {
      // 취소했거나 창을 열지 못했다. 까닭은 창을 열 때 이미 알렸다
    });
  });
}

/** 화면이 바뀌어 창이 새것이 되면 새 창에도 묶는다. */
function wireModalHide(): void {
  const modal = document.getElementById('erpStageOverrideModal');
  if (!modal || modal === wiredModal) return;
  wiredModal = modal;
  // 취소 · ESC · 바깥 누르기로 닫으면 기다리던 일을 지우고 고르는 칸을 되돌린다
  modal.addEventListener('hide.bs.modal', settlePendingCancel);
}

function wireUi(): void {
  document.querySelectorAll('[data-erp-stage-override-open]').forEach(wireOpenButton);
  listenOnce('erp-stage-override-to', 'change', syncModeHint);
  listenOnce('erp-stage-override-include-as', 'change', syncModeHint);
  listenOnce('erp-stage-override-submit', 'click', submitOverride);
  wireModalHide();
  watchStageField();
}

/** 창을 닫은 취소는 `onCancel` 이 이미 치웠다. 창을 열기도 전에 거절된 것만 알린다. */
function unlessCancelled(run: () => void): (reason: unknown) => void {
  return (reason) => {
    if (reason instanceof Error && reason.message === 'cancelled') return;
    run();
  };
}

/**
 * 현황 화면의 상태 고르는 칸에서 쓴다. 단계를 되돌리거나 건너뛰면 사유를 묻는 창을 띄운다.
 * @returns 창을 띄웠으면 true. 그때 부르는 쪽은 상태를 따로 저장하지 않는다.
 */
function interceptStatusChange(
  orderId: number | string | null | undefined,
  fromStatus: string | null | undefined,
  toStatus: string | null | undefined,
  onDone?: ((ok: boolean) => void) | null,
): boolean {
  if (!needsOverride(fromStatus, toStatus)) return false;
  const giveUp = (): void => { onDone?.(false); };
  if (!canOverride()) {
    window.alert(forceMoveNotice(fromStatus, toStatus) + '\n관리자만 강제 변경할 수 있습니다.');
    giveUp();
    return true;
  }
  if (!confirmForceMove(fromStatus, toStatus)) {
    giveUp();
    return true;
  }
  openModal({
    orderId,
    fromStage: fromStatus,
    toStage: toStatus,
    skipReload: true,
    onSuccess: () => {
      if (onDone) onDone(true);
      else window.location.reload();
    },
    onCancel: giveUp
  }).catch(unlessCancelled(giveUp));
  return true;
}

/** 창을 띄워 물어볼 주문과 그냥 저장해도 되는 주문을 가른다. */
function splitOrders(orders: PickedOrder[], to: string): { asking: PickedOrder[]; normalIds: string[] } {
  const asking: PickedOrder[] = [];
  const normalIds: string[] = [];
  for (const order of orders) {
    const id = String(order?.orderId ?? '');
    if (!id) continue;
    const from = String(order.fromStage || '').trim();
    if (!from || needsOverride(from, to)) asking.push(order);
    else normalIds.push(id);
  }
  return { asking, normalIds };
}

/**
 * 여러 건을 한꺼번에 바꿀 때 쓴다. 되돌리거나 건너뛰는 주문이 있으면 사유를 묻는 창을 띄운다.
 * @returns 창을 띄웠으면 true. 그때 부르는 쪽은 상태를 따로 저장하지 않는다.
 */
function interceptBulkStatusChange(
  items: PickedOrder[] | null | undefined,
  toStatus: string | null | undefined,
  handlers?: BulkHandlers | null,
): boolean {
  const to = String(toStatus || '').trim();
  if (!Object.prototype.hasOwnProperty.call(RANK, to)) return false;
  const { asking, normalIds } = splitOrders(Array.isArray(items) ? items : [], to);
  if (!asking.length) return false;
  const giveUp = (): void => { handlers?.onDone?.(false); };

  if (!canOverride()) {
    window.alert(forceMoveNotice(asking[0]?.fromStage, to) + '\n관리자만 강제 변경할 수 있습니다.');
    giveUp();
    return true;
  }
  if (!confirmForceMoveBulk(asking.length, to)) {
    giveUp();
    return true;
  }
  openModal({
    orderIds: asking.map((order) => order.orderId ?? ''),
    fromStages: asking.map((order) => order.fromStage),
    toStage: to,
    bulk: true,
    skipReload: true,
    onSuccess: () => {
      if (normalIds.length && handlers?.applyNormal) {
        handlers.applyNormal(normalIds);
        return;
      }
      handlers?.onDone?.(true);
      window.location.reload();
    },
    onCancel: giveUp
  }).catch(unlessCancelled(giveUp));
  return true;
}

function listenToDocument(): void {
  const page = window as OrderPage;
  // 옛 스크립트도 같은 이름을 본다. 둘이 한 탭에 있어도 문서 듣기는 한 번만 묶인다
  if (page.__FOMS_STAGE_OVERRIDE_BOUND) return;
  page.__FOMS_STAGE_OVERRIDE_BOUND = true;
  document.addEventListener('DOMContentLoaded', wireUi); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
  document.addEventListener('foms:main-content-swapped', wireUi); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
  document.addEventListener('foms:erp-shell-fragment-swapped', wireUi); // perf-ok: 위 창 표시로 탭마다 한 번만 묶는다
}

/** 화면을 열 때마다 부른다. */
export function startStageOverride(): void {
  offer(STAGE_OVERRIDE, {
    RANK,
    LABELS,
    BLOCK_MSG,
    classifyMove,
    needsOverride,
    canOverride,
    openModal,
    interceptStatusChange,
    interceptBulkStatusChange,
    noteCurrentStage,
    noteServerStage,
    confirmForceMove,
    drawingWarningText,
    asOverlayKeptText,
    closeItemsText,
    wireUi
  }, { forOldScripts: true });
  forgetStages();
  listenToDocument();
  wireUi();
}

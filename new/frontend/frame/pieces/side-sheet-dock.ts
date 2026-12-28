/** 가로로 든 태블릿의 주문 현황에서는 서랍을 오른쪽에 늘 펴 두고 첫 주문을 보여 준다. */

import { DOCK_SHEET_CLASS, cancelHiding, ensureSheet, fold, isDocked, isShowingSelection, open } from './side-sheet-panel';

/** 본문이 서랍 너비만큼 비켜서게 하는 표시. */
const DOCK_BODY_CLASS = 'foms-tablet-dock-active';

export function isOrdersScreen(): boolean {
  return !!document.querySelector('.erp-dashboard-orders');
}

function selectFirstRow(): void {
  // 사람이 고른 줄이 살아 있으면 바꾸지 않는다.
  if (isShowingSelection()) return;
  // 태블릿 가로에서는 PC 표가 감춰져 있어 작업 목록 표를 먼저 본다.
  const row = document.querySelector('.foms-tablet-workqueue-wrap tr.erp-main-row[data-order-id]') ??
    document.querySelector('#erp-grid tr.erp-main-row[data-order-id]');
  open(row?.getAttribute('data-order-id') ?? null, row, { noFocus: true });
}

function applyDock(): void {
  const { root } = ensureSheet();
  cancelHiding();
  document.body.classList.add(DOCK_BODY_CLASS);
  root.classList.add(DOCK_SHEET_CLASS);
  root.hidden = false;
  root.classList.add('is-open');
  selectFirstRow();
}

function removeDock(): void {
  if (!isDocked()) return;
  const sheet = ensureSheet();
  document.body.classList.remove(DOCK_BODY_CLASS);
  sheet.root.classList.remove(DOCK_SHEET_CLASS);
  fold(sheet);
  sheet.root.hidden = true;
  sheet.body.innerHTML = '';
}

export function reevaluateDock(cohortActive: boolean): void {
  if (cohortActive && isOrdersScreen()) applyDock();
  else removeDock();
}

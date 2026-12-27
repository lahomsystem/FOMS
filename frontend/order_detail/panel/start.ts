/** 대시보드의 단추에 할 일을 건다. */
import { ask, offer } from '../../shell/hub';
import { goToDrawingDesk, showOrderFromAddress } from './arrive';
import { wireBulkBar } from './bulk';
import { wireBodyClicks } from './clicks';
import { wireDateInputs } from './dates';
import { loadOrderDetail, safeJsonFetch } from './detail';
import { wireFilterForm, wireFilterTiles } from './filters';
import { wireDetailFolds } from './fold';
import type { makeGridResize } from './grid-resize';

function initErpDashboardBoundaryResize(): void {
  const table = document.querySelector<HTMLTableElement>('#erp-grid.erp-dashboard-grid-resizable');
  if (!table) return;
  ask<ReturnType<typeof makeGridResize>>('ERPGridBoundaryResize')?.init({
    tableSelector: table,
    resetButtonSelector: '#erp-grid-reset-column-widths',
    storageKey: 'foms:erp-dashboard:boundary-widths:v2'
  });
}

/** 화면 요소에 거는 일이라 화면을 갈아 끼울 때마다 다시 한다. 문서에 거는 클릭 듣기만 한 번이다. */
function fomsErpDashboardInitMain(): void {
  ask<() => void>('fomsSyncErpDashboardUserGlobals')?.();
  initErpDashboardBoundaryResize();
  showOrderFromAddress();
  wireFilterForm();
  wireDetailFolds();
  goToDrawingDesk();
  wireFilterTiles();
  wireBodyClicks();
  wireBulkBar();
  wireDateInputs();
}

function fomsErpDashboardScheduleMainInit(): void {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fomsErpDashboardInitMain); // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
  else fomsErpDashboardInitMain();
}

let started = false;

/** 한 번만 시작한다. 그 뒤로는 화면을 갈아 끼웠다는 신호를 받을 때마다 새 화면에 다시 건다. */
export function startDashboardDetail(): void {
  if (started) return;
  started = true;
  offer('loadOrderDetail', loadOrderDetail, { forOldScripts: true });
  offer('safeJsonFetch', safeJsonFetch, { forOldScripts: true });
  fomsErpDashboardScheduleMainInit();
  document.addEventListener('foms:erp-shell-fragment-swapped', () => { // perf-ok: 대시보드 묶음은 entry.ts 가 문서마다 한 번만 싣는다
    if (document.querySelector('#main-content .erp-dashboard')) fomsErpDashboardInitMain();
  });
}

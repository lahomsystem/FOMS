/**
 * 태블릿 옆 서랍을 켠다. 가로로 든 터치 태블릿에서, 서랍 CSS 가 실린 화면에서만 움직인다.
 * CSS 가 `--foms-tablet-ui: ready` 를 적어 두므로 CSS 없는 화면에서는 줄을 눌러도 옛 동작 그대로다.
 */

import { ask, offer } from '../../shell/hub';
import { whenRead } from '../head/ready';
import { isOrdersScreen, reevaluateDock } from './side-sheet-dock';
import { close, open, shownSheet } from './side-sheet-panel';

const BOUND = '__FOMS_TABLET_SHEET_BOUND';
const COHORT = '(min-width: 992px) and (orientation: landscape) and (pointer: coarse)';
/** CSS 가 늦게 먹을 때 기다려 보는 화면 그리기 횟수. */
const MOST_FRAMES = 20;

/** 누르면 서랍이 열리는 줄과 카드. */
const ROW_SELECTOR = [
  '.foms-tablet-workqueue-wrap tr.erp-main-row[data-order-id]',
  '#erp-grid tr.erp-main-row[data-order-id]',
  '.foms-completion-grid tbody tr[data-order-id]',
  '.erp-as-dashboard .erp-pro-table-wrapper tbody tr[data-order-id]',
  '.erp-history-mobile-shell tr.history-main-row[data-order-id]',
  '.foms-drawing-gallery-card[data-order-id]',
  '#shipment-dashboard-table tbody tr[data-order-id]',
].join(', ');
/** 줄 안에서 따로 할 일이 있는 것. */
const INTERACTIVE = 'a, button, input, select, label, textarea, [role="button"], .form-check';

function start(): void {
  const media = window.matchMedia(COHORT);
  // CSS 는 한 번 실리면 그대로라 '실렸다'만 기억한다.
  let ready = false;
  const uiReady = (): boolean => {
    if (ready || !document.body) return ready;
    ready = window.getComputedStyle(document.body).getPropertyValue('--foms-tablet-ui').trim() === 'ready';
    return ready;
  };
  const cohortActive = (): boolean => media.matches && uiReady();
  const redock = (): void => reevaluateDock(cohortActive());

  document.addEventListener('click', (event) => {
    if (!cohortActive()) return;
    const target = event.target as Element | null;
    // 도면 작은 그림은 전체 화면으로 보는 창이 맡는다.
    if (!target?.closest || target.closest('[data-foms-drawing-viewer]')) return;
    const row = target.closest(ROW_SELECTOR);
    if (!row) return;
    // 줄 자체가 role="button" 이면 그 줄을 누른 것이 곧 서랍을 여는 일이다.
    const inner = target.closest(INTERACTIVE);
    if (inner && inner !== row && row.contains(inner)) return;
    event.preventDefault();
    open(row.getAttribute('data-order-id'), row);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && shownSheet()) close();
  });

  const onMediaChange = (): void => {
    redock();
    if (!cohortActive()) close();
  };
  if (typeof media.addEventListener === 'function') media.addEventListener('change', onMediaChange);
  else if (typeof media.addListener === 'function') media.addListener(onMediaChange);

  document.addEventListener('foms:main-content-swapped', redock);
  document.addEventListener('foms:erp-shell-fragment-swapped', redock);

  const dockWhenStyled = (frame: number): void => {
    if (media.matches && isOrdersScreen() && !uiReady() && frame < MOST_FRAMES) {
      requestAnimationFrame(() => dockWhenStyled(frame + 1));
      return;
    }
    redock();
  };
  whenRead(() => dockWhenStyled(0));
}

if (!ask(BOUND)) {
  offer(BOUND, true, { forOldScripts: true });
  start();
}

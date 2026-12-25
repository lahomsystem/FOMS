/** AS 일정 추천 창. 고칠 권한이 있는 사람에게만 있다. */
import { stopWhenRemoved } from '../../shell/screen';
import type { Presses } from '../lib/listen';
import { pressFirst } from '../lib/listen';
import { addLink, removeLink } from './link';
import { openRecommendations } from './load';
import { openMap } from './map';
import { dropMovedModals, moveModalsOut, recommendModal } from './modals';
import { warmUpSoon } from './prewarm';
import { shared } from './shared';

const SWAPPED = 'foms:main-content-swapped';

const PRESSES: Presses = {
  '#shipment-as-recommend-btn, [data-shipment-as-recommend-open]': () => {
    moveModalsOut();
    void openRecommendations();
  },
  '.js-shipment-as-rec-cancel': (button) => void removeLink(button),
  '#shipmentAsRecommendModal .js-shipment-as-rec-map': openMap,
  '#shipmentAsRecommendModal .js-shipment-as-rec-apply:not(:disabled)': (button) => void addLink(button),
};

function onClick(event: MouseEvent): void {
  if (event.target instanceof Element && pressFirst(event.target, PRESSES)) event.preventDefault();
}

/** 넣거나 뺀 뒤 화면이 새로 왔다. 보고 있던 창은 그대로 두고 내용만 다시 받는다. */
function onSwapped(): void {
  if (!document.querySelector('#shipment-dashboard-table, [data-ship-pc-table-deferred]')) return;
  moveModalsOut();
  warmUpSoon();
  if (!recommendModal()?.classList.contains('show') || !shared().needsReload) return;
  shared().needsReload = false;
  void openRecommendations();
}

export function startRecommendations(root: HTMLElement): void {
  if (document.getElementById('shipment-dashboard-config')?.dataset.canEdit !== 'true') return;
  shared().needsReload = false;
  moveModalsOut();
  // 줄이나 카드의 다른 듣기보다 먼저 받는다.
  document.addEventListener('click', onClick, true);
  document.addEventListener(SWAPPED, onSwapped);
  stopWhenRemoved(root, [
    () => document.removeEventListener('click', onClick, true),
    () => document.removeEventListener(SWAPPED, onSwapped),
    dropMovedModals,
  ]);
  warmUpSoon();
}

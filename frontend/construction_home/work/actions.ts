/** 처리 단추 나누기. PC 목록 · 태블릿 · 휴대폰 카드 · 현장 상세의 단추가 모두 같은 이름표를 쓴다. */

import { offer } from '../../shell/hub';
import { openCompleteGate } from '../gate/sheet';
import { openAsAcceptModal, openAsReuploadModal, submitAsAccept } from './as-accept';
import { openComplete, submitComplete } from './complete';
import { openReupload, paintCount, submitReupload } from './reupload';
import { askWorkFail, startConstruction } from './start';

/** 단추의 `data-action` 에 적힌 이름과 하는 일. */
const ACTIONS = new Map<string, (orderId: string) => unknown>([
  ['startConstruction', startConstruction],
  ['completeConstruction', openComplete],
  ['openCompleteGate', openCompleteGate],
  ['constructionFail', askWorkFail],
  ['reuploadConstructionPhotos', openReupload],
  ['openAsAcceptModal', openAsAcceptModal],
  ['openAsReuploadModal', openAsReuploadModal],
]);

function onAction(event: Event): void {
  const button = (event.target as Element).closest('.erp-construction-action');
  const orderId = button?.getAttribute('data-order-id');
  const action = button?.getAttribute('data-action');
  if (!button || !orderId || !action) return;
  // 열린 AS 에 또 접수하면 서버가 막는다. 창을 열기 전에 먼저 알린다.
  if (button.getAttribute('data-as-open') === '1' && (action === 'openAsAcceptModal' || action === 'openAsReuploadModal')) {
    window.alert('이미 접수된 AS입니다. 처리가 끝났으면 AS 방문 카드에서 [AS 처리 완료]를 눌러 주세요.');
    return;
  }
  ACTIONS.get(action)?.(orderId);
}

export function bindPcWork(root: HTMLElement): void {
  root.addEventListener('click', onAction);
  root.querySelector('#erp-cons-complete-btn')?.addEventListener('click', () => { void submitComplete(); });
  root.querySelector('#erp-cons-reupload-btn')?.addEventListener('click', () => { void submitReupload(); });
  root.querySelector('#erp-cons-as-btn')?.addEventListener('click', () => { void submitAsAccept(); });
  root.querySelector('#erp-cons-reupload-input')?.addEventListener('change', paintCount);
  // 재시공을 취소한 뒤 이어서 AS 를 접수하는 옛 스크립트가 window 에서 이 이름을 찾는다.
  offer('openAsAcceptModal', openAsAcceptModal, { forOldScripts: true });
}

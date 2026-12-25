/** 알림톡 보내기의 시작 파일. 주문 화면이 조각으로 갈려도 남도록 누름을 document 에서 받고, 탭마다 한 번만 묶는다. */
import { offer } from '../shell/hub';
import { onPickerClick, openPicker, mountPicker } from './picker';
import { ensureSaved, onConfirmClick, onSendClick, openSendModal } from './send';
import { reasonLabel } from './send_preview';

declare global {
  interface Window { __FOMS_ALIMTALK_BOUND?: boolean }
}

function start(): void {
  if (window.__FOMS_ALIMTALK_BOUND) return;
  window.__FOMS_ALIMTALK_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 함께 보는 표시라 두 번 보내지 않는다

  document.addEventListener('click', onSendClick); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('click', onConfirmClick); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('click', onPickerClick); // perf-ok: 위 표시로 탭마다 한 번만 묶는다

  offer('erpOpenAlimtalkModal', openSendModal, { forOldScripts: true });
  offer('erpOpenAlimtalkPicker', openPicker, { forOldScripts: true });
  offer('erpMountAlimtalkPickerModal', mountPicker, { forOldScripts: true });
  // 공유 링크(erp-share.js)와 보낸 기록 표시(erp-alimtalk-trace.js)가 이 이름으로 부른다.
  offer('fomsErpEnsureSavedForSend', ensureSaved, { forOldScripts: true });
  offer('erpAlimtalkReasonLabel', reasonLabel, { forOldScripts: true });
}

start();

/** 긴급 호출 창의 시작 파일. 문서마다 한 번만 돈다. 창을 여는 단추는 화면 조각에도 들어 있어 누름을 document 에서 받는다. */
import { offer } from '../shell/hub';
import { onClick, onInput, openCall } from './call';
import { clearOrder, getOrder, onSearchInput, openSearch, pickOrder, setOrder } from './call_order';

declare global {
  interface Window { __FOMS_URGENT_CALL_BOUND?: boolean }
}

function start(): void {
  if (window.__FOMS_URGENT_CALL_BOUND) return;
  window.__FOMS_URGENT_CALL_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 함께 보는 표시라 두 번 묶이지 않는다

  offer('fomsUrgentOrder', {
    set: setOrder, get: getOrder, clear: clearOrder, openSearch, onInput: onSearchInput, pick: pickOrder,
  }, { forOldScripts: true });
  offer('fomsUrgentCall', { open: openCall }, { forOldScripts: true });

  document.addEventListener('input', onInput);
  document.addEventListener('click', onClick);
}

start();

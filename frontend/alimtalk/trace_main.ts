/** 보낸 기록 칩과 이력 창의 시작 파일. 문서마다 한 번만 돈다. 칩 자리와 창은 화면 조각에 들어 있어 누름과 알림을 document 에서 받는다. */
import { offer } from '../shell/hub';
import { onDataLoaded, onShareUpdate, onTraceUpdate, renderChips } from './trace';
import { onOpenClick, openHistory } from './trace_history';

declare global {
  interface Window { __FOMS_ALIMTALK_TRACE_BOUND?: boolean }
}

function start(): void {
  if (window.__FOMS_ALIMTALK_TRACE_BOUND) return;
  window.__FOMS_ALIMTALK_TRACE_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 함께 보는 표시라 두 번 묶이지 않는다

  document.addEventListener('click', onOpenClick);
  document.addEventListener('foms:alimtalk-trace-update', onTraceUpdate);
  document.addEventListener('foms:share-trace-update', onShareUpdate);
  document.addEventListener('foms:erp-structured-loaded', onDataLoaded);

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', onDataLoaded);
  } else {
    onDataLoaded();
  }

  offer('erpAlimtalkTraceRender', renderChips, { forOldScripts: true });
  offer('erpOpenAlimtalkTracePanel', openHistory, { forOldScripts: true });
}

start();

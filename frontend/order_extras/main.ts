/** 주문서 금액 칸의 추가 항목과 프리셋을 켠다. */
import { startPresets } from './presets';
import { box, extraItems, startRows } from './rows';

function start(): void {
  const place = box();
  if (!place || place.dataset.started === '1') return;
  place.dataset.started = '1';
  startRows(place);
  startPresets(place);
}

// 주문서 스크립트는 따로 묶여 있어 window 에서 찾아 쓴다.
(window as Window & { erpExtraItems?: typeof extraItems }).erpExtraItems = extraItems; // noqa: FOMS1 — 따로 묶인 주문서 스크립트가 부른다

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); // perf-ok: 문서마다 한 번만 울린다
else start();

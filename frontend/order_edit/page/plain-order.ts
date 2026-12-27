/** 예전 주문서(온라인 · 직접입력 칸을 쓰는 폼)를 주문 고치기 화면에서 켠다. */
import { adjustTextareaHeight } from '../shared/orderer';
import { startMeasurementTime } from './measurement-time';
import { startOnlineOptionText } from './online-option-text';
import { startOptionEntry } from './option-entry';
import { startRegionalOrder } from './regional-order';

/** 결제금액은 숫자만 남기고 세 자리마다 쉼표를 찍는다. */
function startPaymentAmount(): void {
  const amount = document.querySelector<HTMLInputElement>('#payment_amount');
  amount?.addEventListener('input', () => {
    const digits = amount.value.replace(/[^\d]/g, '');
    amount.value = digits && parseInt(digits, 10).toLocaleString('ko-KR');
  });
}

/** 다른 화면에 끼워 넣은 주문서에서는 움직이지 않는다. 옛 스크립트처럼 화면이 다 실린 뒤에 켠다. */
export function startPlainOrder(): void {
  const page = document.getElementById('edit-order-page');
  if (!page) return;
  document.addEventListener('DOMContentLoaded', () => { // perf-ok: 문서마다 한 번만 울린다
    startOptionEntry();
    document.querySelectorAll<HTMLElement>('.auto-resize').forEach((area) => adjustTextareaHeight(area));
    startPaymentAmount();
    // 고른 말에 맞춰 시각을 비운 뒤에 온라인 옵션 글을 고쳐야 하므로 먼저 켠다.
    startMeasurementTime(page.dataset.measurementTime ?? '');
    startRegionalOrder();
    startOnlineOptionText();
  });
}

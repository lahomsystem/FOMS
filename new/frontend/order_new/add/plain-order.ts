/** 예전 주문 양식의 접수 시각 · 결제금액 · 실측시간 칸을 돌본다. */
import { field, fitTextHeight } from './field';
import { startMeasurementTime } from './measurement-time';
import { today, timeNow } from './now';
import { startOptionEntry } from './option-entry';
import { startOptionText } from './option-text';
import { startRegionalFields } from './regional-fields';

/** 서버가 넣어 둔 값 대신 쓰는 사람의 컴퓨터 시각으로 채운다. */
function fillReceivedTime(): void {
  const now = new Date();
  const date = field('received_date');
  const time = field('received_time');
  if (date) date.value = today(now);
  if (time) time.value = timeNow(now);
}

function startPaymentAmount(): void {
  const amount = field('payment_amount');
  amount?.addEventListener('input', () => {
    const digits = amount.value.replace(/[^\d]/g, '');
    amount.value = digits && parseInt(digits, 10).toLocaleString('ko-KR');
  });
}

export function startPlainOrder(): void {
  startOptionText();
  fillReceivedTime();
  startOptionEntry();
  document.querySelectorAll<HTMLElement>('.auto-resize').forEach(fitTextHeight);
  startPaymentAmount();
  startMeasurementTime();
  startRegionalFields();
}

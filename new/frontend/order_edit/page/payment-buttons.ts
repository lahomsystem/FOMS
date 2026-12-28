/** 예약금과 잔금의 확인 단추를 누르면 확인 상태를 바꾼다. 바꿀 권한이 없는 사람의 단추에는 표지가 없어 아무 일도 없다. */
import { erpTogglePayment } from '../shared/payment-toggle';

function onPress(event: Event): void {
  const button = event.target instanceof Element ? event.target.closest<HTMLElement>('[data-payment-toggle]') : null;
  if (!button) return;
  void erpTogglePayment(button, button.dataset.paymentToggle === 'balance' ? 'balance' : 'deposit');
}

/** 주문서를 갈아 끼워도 문서는 그대로라 한 번만 부른다. 두 번 걸면 한 번 눌러도 두 번 바뀐다. */
export function startPaymentButtons(): void {
  document.addEventListener('click', onPress); // perf-ok: main.ts 가 처음 돌 때 한 번만 부른다
}

/** 주문 보류의 시작 파일. 문서마다 한 번만 돈다. */
import { openHold } from './dialog/open';
import { settleAfter } from './gate/after';
import { guardFetch } from './gate/fetch';
import { quietAlerts } from './gate/quiet';
import { onScreen } from './lib/screen';
import { showKeptToast } from './lib/toast';
import { isInSlot, settleSlot, startSlot } from './order/slot';
import { watchStage } from './order/stage';

/** 목록과 주문 화면의 [보류] · [보류 풀기]. 목록은 그때그때 새로 그려지므로 문서에서 듣는다. */
function onPress(event: MouseEvent): void {
  const button = event.target instanceof Element ? event.target.closest<HTMLElement>('[data-hold-do]') : null;
  const orderId = Number(button?.dataset.orderId);
  if (!button || !orderId) return;
  // 카드나 줄을 누른 것으로 치면 주문이 함께 열린다.
  event.preventDefault();
  event.stopPropagation();
  const isInOrder = isInSlot(button);
  const { holdDo } = button.dataset;
  const saving = holdDo === 'free' || holdDo === 'more' ? holdDo : 'hold';
  void openHold(saving, orderId, {
    returnTo: () => (button.isConnected ? button : onScreen(`[data-hold-do][data-order-id="${orderId}"]`)),
    onSaved: isInOrder ? settleSlot : settleAfter(button),
  });
}

const start = (): void => { void startSlot(); };

if (document.getElementById('order-hold-root')) {
  guardFetch();
  quietAlerts();
  showKeptToast();
  watchStage();
  document.addEventListener('click', onPress, true);
  // 태블릿 옆 창처럼 주문 화면만 갈아 끼우는 곳은 이 파일을 다시 실행하지 않는다.
  document.addEventListener('foms:main-content-swapped', start); // perf-ok: 켠 화면은 data-hold-started 로 건너뛴다
  start();
}

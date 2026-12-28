/** 새 주문 화면의 시작 파일. 주문서 묶음(order-edit)이 읽을 값을 먼저 두어야 하므로 그보다 앞에 싣는다. */
import { openAskedTab, setSheetValues, startReceivedTime } from './add/order-sheet';
import { startPlainOrder } from './add/plain-order';

setSheetValues();
document.addEventListener('DOMContentLoaded', () => { // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
  startPlainOrder();
  openAskedTab();
  startReceivedTime();
});

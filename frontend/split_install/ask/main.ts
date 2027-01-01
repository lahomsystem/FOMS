/** 주문 화면의 분할시공. 문서마다 한 번만 돈다. */
import { offer } from '../../shell/hub';
import { askAfterSave } from './after-save';
import { onPress, startSlot } from './slot';

const STARTED = 'splitInstallAsk';

if (!document.documentElement.dataset[STARTED]) {
  document.documentElement.dataset[STARTED] = '1';
  offer('fomsSplitAsk', askAfterSave, { forOldScripts: true });
  document.addEventListener('click', onPress);
  // 태블릿 옆 창처럼 주문 화면만 갈아 끼우는 곳은 이 파일을 다시 실행하지 않는다.
  document.addEventListener('foms:main-content-swapped', startSlot);
  startSlot();
}

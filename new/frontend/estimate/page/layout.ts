/** 계산기 높이를 창에 맞추고, 저장하지 않은 견적을 두고 나가려 하면 붙잡는다. */

import { hear } from '../base/leaving';
import { pageZoom } from '../../shell/zoom';
import { getEstimates } from '../state';

const HEIGHT = '--wdcalculator-shell-height';
/** 이보다 좁은 창에서는 화면을 위아래로 쌓으므로 높이를 묶지 않는다. */
const WIDE_PX = 992;
const LEAST_HEIGHT_PX = 520;
const BOTTOM_GAP_PX = 16;
const LEAVING = '작성 중인 견적이 저장되지 않았습니다. 페이지를 떠나면 내용이 사라집니다.';

function syncLayout(): void {
  const container = document.querySelector<HTMLElement>('.wdcalculator-container');
  const shell = document.querySelector('.wdcalculator-shell');
  if (!container || !shell) return;
  if (window.innerWidth < WIDE_PX) {
    container.style.removeProperty(HEIGHT);
    return;
  }
  const room = window.innerHeight - shell.getBoundingClientRect().top - BOTTOM_GAP_PX;
  container.style.setProperty(HEIGHT, `${Math.max(LEAST_HEIGHT_PX, Math.floor(room / pageZoom()))}px`);
}

/** 다음에 그릴 때 높이를 맞춘다. */
export function requestLayoutSync(): void {
  window.requestAnimationFrame(syncLayout);
}

/** 창 크기와 다 실린 때는 window 만 알려 준다. */
export function startLayoutSync(): void {
  hear(window, 'resize', requestLayoutSync);
  hear(window, 'load', requestLayoutSync);
  requestLayoutSync();
}

function holdUnsaved(event: BeforeUnloadEvent): void {
  if (!getEstimates().length) return;
  event.preventDefault();
  event.returnValue = LEAVING;
}

/** 화면을 떠나는 때는 window 만 알려 준다. */
export function startUnsavedGuard(): void {
  window.addEventListener('beforeunload', holdUnsaved);
}

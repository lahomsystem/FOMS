/** 단추를 누르면 휴대폰이 짧게 떤다. 움직임 줄이기를 켠 기기에서는 떨지 않는다. */

import { offer } from '../../shell/hub';
import { once } from './once';

const TARGETS = '.foms-btn, .erp-mobile-queue-card__action, [data-foms-haptic]';

function fomsHapticTap(): void {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  if (navigator.vibrate) navigator.vibrate(12);
}

offer('fomsHapticTap', fomsHapticTap, { forOldScripts: true });

once('__FOMS_HAPTIC_BOUND', () => {
  document.addEventListener('click', (ev) => {
    if (!(ev.target as Element).closest(TARGETS)) return;
    // 다른 스크립트가 이름을 바꿔 걸면 그것을 부른다.
    (window as Window & { fomsHapticTap?: () => void }).fomsHapticTap?.();
  });
});

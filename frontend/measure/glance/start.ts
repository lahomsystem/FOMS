/** 휴대폰 목록의 시작. */
import { startReveal } from './reveal';
import { startSheet } from './sheet';
import { startSwipe } from './swipe';
import { startTabs } from './tabs';
import { startVisit } from './visit';

/** 누름을 받는 차례가 있다. 체크가 먼저 받아야 그 줄이 열리지 않는다. */
export function startGlance(leaving: AbortSignal): void {
  startVisit(leaving);
  startTabs(leaving);
  startSwipe(leaving);
  startSheet(leaving, startReveal(leaving));
}

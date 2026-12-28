/** 휴대폰 주문 목록의 두 가지 일을, 처음 한 번 하고 본문을 갈아 끼울 때마다 다시 한다. */
import { focusSoon } from './focus-card';
import { watchListEnd } from './more-cards';

/** 문서에 거는 것이라 한 번이면 된다. 옛 스크립트가 이미 듣고 있는 탭에서는 그쪽에 맡긴다. */
function keepDoing(key: string, oldScript: string, work: () => void): void {
  const page = document.documentElement;
  if (page.dataset[key] || oldScript in window) return;
  page.dataset[key] = 'listening';
  work();
  document.addEventListener('foms:main-content-swapped', work);
}

keepDoing('moreCards', '__FOMS_MOBILE_QUEUE_SCROLL_BOUND', watchListEnd);
keepDoing('focusCard', '__FOMS_MOBILE_QUEUE_FOCUS_BOUND', focusSoon);

/** 알림 짚어 주기의 시작 파일. 옛 스크립트가 이미 도는 문서에서는 아무것도 하지 않는다. */
import { focusFromUrl, onListRendered } from './focus';

const page = window as Window & { __FOMS_NOTIF_FOCUS_BOUND?: boolean };
if (!page.__FOMS_NOTIF_FOCUS_BOUND) {
  page.__FOMS_NOTIF_FOCUS_BOUND = true;
  document.addEventListener('foms:notif-list-rendered', onListRendered);
  // 셸이 화면만 갈아 끼우며 이 주소로 올 수도 있다.
  document.addEventListener('foms:main-content-swapped', focusFromUrl);
  focusFromUrl();
}

/** 생산 첫 화면의 어느 탭에서나 도는 것. 영어 글 바꾸기는 다른 스크립트가 쓰므로 가장 먼저 시작한다. */

import { startLang } from '../common/lang';
import { startRowReturn } from '../common/row-return';
import { startStylusTap } from '../common/stylus-tap';
import { startHomeActions } from '../home/home';
import { root } from '../lib/home';
import { startHome } from '../lib/start';

startHome(root, 'home', () => {
  startLang();
  startStylusTap();
  startHomeActions();
  startRowReturn();
});

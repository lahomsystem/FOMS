/** 주문 목록 화면의 시작 파일. */
import { askFirst } from '../shell/ask-first';
import { startScreen } from '../shell/start';
import { OLD_LIST } from './page/once';
import { startListTools } from './page/tools';

startScreen('.order-list-container', OLD_LIST, (list) => {
  askFirst(list);
  startListTools();
});

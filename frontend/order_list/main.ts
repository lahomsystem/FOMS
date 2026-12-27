/** 주문 목록 화면의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { startListTools } from './page/tools';
import { startTrashConfirm } from './page/trash-confirm';

const list = document.querySelector<HTMLElement>('.order-list-container');
if (list) {
  startTrashConfirm(list);
  startListTools();
}

/** 휴지통 화면과 휴대폰 주문 삭제의 시작 파일. 화면을 열 때마다 처음부터 다시 돈다. */
import { startMobileDelete } from './page/mobile-delete';
import { startTrashPage } from './page/trash-page';

const trash = document.querySelector<HTMLElement>('.otrash-page');
if (trash) startTrashPage(trash);
else startMobileDelete();

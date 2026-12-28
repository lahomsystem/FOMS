/** 협력사 화면의 틀. 어느 화면에서나 도는 것만 묶는다. */
import { bindBoard, revealActiveChip } from './board';
import { bindNotice } from './notice';
import { bindPush } from './push';
import { bindSheets } from './sheet';

bindBoard();
revealActiveChip();
document.querySelectorAll<HTMLElement>('[data-pp-webpush]').forEach((root) => { void bindPush(root); });
bindSheets();
const notice = document.querySelector<HTMLElement>('[data-pp-notice]');
if (notice) bindNotice(notice);

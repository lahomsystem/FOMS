/** 회사 관리 화면들의 시작 파일. 화면마다 문서를 새로 열므로 한 번만 돈다. */
import { askBeforeSubmit } from './users/confirm';
import { startMenuChoice } from './users/menu-choice';

askBeforeSubmit(document);
document.querySelectorAll<HTMLElement>('[data-menu-choice]').forEach(startMenuChoice);

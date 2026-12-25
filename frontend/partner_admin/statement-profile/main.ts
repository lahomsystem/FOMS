/** 거래명세서 양식 화면의 시작 파일. */
import { openForm } from './form';

const root = document.querySelector<HTMLElement>('[data-sp-root]');
if (root) openForm(root);

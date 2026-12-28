/** 쓰는 글이 휴대폰에서 어떻게 보일지 그린다. */
import type { Side } from './audience';
import { need } from './parts';

export interface Look {
  title: string;
  body: string;
  isPopup: boolean;
  isPinned: boolean;
  side: Side;
}

export function drawPreview(root: HTMLElement, look: Look): void {
  const write = (selector: string, text: string): void => { need(root, selector).textContent = text; };
  const hide = (selector: string, isHidden: boolean): void => { need(root, selector).classList.toggle('d-none', isHidden); };
  const title = look.title.trim() || '제목이 여기에 보여요';
  write('[data-preview-title]', title);
  write('[data-preview-body]', look.body.trim() || '내용이 여기에 보여요.');
  write('[data-preview-list-title]', title);
  hide('[data-preview-popup]', !look.isPopup);
  hide('[data-preview-list]', look.isPopup);
  hide('[data-preview-pin]', !look.isPinned);
  need(root, '[data-preview-phone]').setAttribute('data-side', look.side);
  write('[data-preview-bar]', look.side === 'partner' ? 'FOMS 협력사' : 'FOMS');
  root.querySelectorAll('[data-preview-side]').forEach((node) => {
    node.classList.toggle('is-active', node.getAttribute('data-preview-side') === look.side);
  });
  write('[data-preview-help]', look.isPopup
    ? '받는 사람이 화면을 열면 가운데 창이 뜨고, [확인]을 눌러야 닫혀요.'
    : '창은 안 뜨고, 공지사항 목록 맨 위(고정이면)나 새 글 자리에 보여요.');
}

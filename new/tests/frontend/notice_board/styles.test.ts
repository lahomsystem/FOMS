/** `!important` 없이도 숨긴 것이 보이지 않는지 본다. 뒤에 실리는 관리자 화면의 스타일까지 함께 넣는다. */
import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';

const SHEETS = ['frontend/notice_board/notice_gallery.css', 'static/css/contexts/admin/notices.css'];

it.each([
  ['foms-notice-thumbs', 'flex'],
  ['foms-notice-thumbs foms-notice-item__thumbs', 'flex'],
  ['foms-notice-thumbs foms-notice-phone__thumbs foms-notice-phone__thumbs--list', 'flex'],
  ['foms-notice-gallery', 'block'],
  ['foms-notice-gallery__nav foms-notice-gallery__nav--prev', 'flex'],
])('숨긴 줄 · 창 · 단추는 보이지 않는다 (%s)', (className, shown) => {
  document.head.innerHTML = SHEETS.map((path) => `<style>${readFileSync(path, 'utf8')}</style>`).join('');
  document.body.innerHTML = `<div class="${className}"></div>`;
  const node = document.body.firstElementChild as HTMLElement;
  expect(getComputedStyle(node).display).toBe(shown);
  node.hidden = true;
  expect(getComputedStyle(node).display).toBe('none');
});

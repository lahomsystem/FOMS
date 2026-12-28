/** 닫힌 검색 창은 보이지 않는다. */

import { readFileSync } from 'node:fs';
import { expect, it, onTestFinished } from 'vitest';
import { showScreen } from './search-screen';

// Vitest 는 CSS 를 import 하면 빈 글로 준다.
const sheet = readFileSync('frontend/search/css/overlay.css', 'utf8');

it('열려 있을 때만 보인다', () => {
  const { dialog } = showScreen();
  const style = document.createElement('style');
  // 브라우저도 닫힌 dialog 를 감추므로, 그것을 끄는 스타일을 함께 넣어 우리 규칙이 감추는지 본다.
  style.textContent = `dialog { display: block; } ${sheet}`;
  document.head.append(style);
  onTestFinished(() => style.remove());
  const display = (): string => getComputedStyle(dialog).display;
  expect(display()).toBe('none');
  dialog.setAttribute('open', '');
  expect(display()).not.toBe('none');
});

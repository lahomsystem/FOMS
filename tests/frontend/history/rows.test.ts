/** PC 표의 화살표. */

import { beforeEach, expect, it, onTestFinished, vi } from 'vitest';
import { need, press } from '../support/screen';
import { ARROW, OLD_SCRIPT, PHOTO, dropListenersAfter, runScript, showScreen } from './history-screen';

const hiddenOf = (root: HTMLElement, id: number) => need(root, `#detail-${id}`).getAttribute('aria-hidden');

beforeEach(dropListenersAfter);

it('화살표를 누르면 그 주문의 제품 정보만 펼치고, 다시 누르면 접는다', async () => {
  const root = showScreen([11, 12]);
  await runScript();
  const arrow = `${ARROW}[data-order-id="12"]`;

  await press(root, arrow);
  expect([hiddenOf(root, 11), hiddenOf(root, 12)]).toEqual(['true', 'false']);
  expect(need(root, arrow).getAttribute('aria-expanded')).toBe('true');
  expect(need(root, arrow).classList.contains('is-open')).toBe(true);

  await press(root, arrow);
  expect(hiddenOf(root, 12)).toBe('true');
  expect(need(root, arrow).getAttribute('aria-expanded')).toBe('false');
  expect(need(root, arrow).classList.contains('is-open')).toBe(false);
});

it('사진은 처음 펼칠 때 받는다', async () => {
  const root = showScreen([11, 12]);
  await runScript();
  const photo = (id: number) => need<HTMLImageElement>(root, `#detail-${id} ${PHOTO}`);
  expect(photo(11).hasAttribute('src')).toBe(false);

  await press(root, `${ARROW}[data-order-id="11"]`);

  expect(photo(11).getAttribute('src')).toBe('/photo/11.jpg');
  expect(photo(11).hasAttribute('data-src')).toBe(false);
  expect(photo(12).hasAttribute('src')).toBe(false);
});

it('화살표를 누른 것은 줄을 누른 것으로 치지 않는다', async () => {
  const root = showScreen([11]);
  await runScript();
  const rowPressed = vi.fn();
  need(root, '.history-main-row').addEventListener('click', rowPressed);

  await press(root, ARROW);

  expect(rowPressed).not.toHaveBeenCalled();
});

it('펼칠 줄이 없으면 화살표도 그대로 둔다', async () => {
  const root = showScreen([11]);
  await runScript();
  need(root, '#detail-11').remove();

  await press(root, ARROW);

  expect(need(root, ARROW).getAttribute('aria-expanded')).toBe('false');
});

it('같은 화면에서 스크립트가 두 번 돌아도 한 번 누르면 펼쳐진다', async () => {
  const root = showScreen([11]);
  await runScript();
  await runScript();

  await press(root, ARROW);

  expect(hiddenOf(root, 11)).toBe('false');
});

it('셸이 화면을 갈아 끼운 뒤에도 화살표가 듣는다', async () => {
  showScreen([11]);
  await runScript();
  const next = showScreen([21]);
  await runScript();

  await press(next, ARROW);

  expect(hiddenOf(next, 21)).toBe('false');
});

it('옛 화면을 본 탭이면 화면을 새로 읽어 옛 스크립트를 걷어 낸다', async () => {
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => {});
  vi.stubGlobal(OLD_SCRIPT, true);
  onTestFinished(() => { reload.mockRestore(); vi.unstubAllGlobals(); });
  const root = showScreen([11]);

  await runScript();
  await press(root, ARROW);

  expect(reload).toHaveBeenCalledTimes(1);
  expect(hiddenOf(root, 11)).toBe('true');
});

/** 화면을 한 번만 띄우는 시작 함수. 옛 화면에는 없던 코드라 새 코드만 본다. */

import { expect, it, onTestFinished, vi } from 'vitest';
import { startScreen } from '../../../frontend/shell/start';

const SCREEN = '[data-test-screen]';
const OLD_SCRIPT = '__fomsTestOldScreen';

/** 셸이 화면 조각을 갈아 끼운 모습. 앞 화면은 사라지고 새 뿌리가 들어온다. */
function swapIn(): HTMLElement {
  document.body.innerHTML = '<section data-test-screen></section>';
  onTestFinished(() => { document.body.innerHTML = ''; });
  return document.querySelector<HTMLElement>(SCREEN)!;
}

it('같은 화면에서 스크립트가 두 번 돌아도 한 번만 띄운다', () => {
  const root = swapIn();
  const start = vi.fn();

  startScreen(SCREEN, OLD_SCRIPT, start);
  startScreen(SCREEN, OLD_SCRIPT, start);

  expect(start.mock.calls).toEqual([[root]]);
});

it('셸이 화면을 다시 갈아 끼우면 새 화면을 띄운다', () => {
  const start = vi.fn();
  swapIn();
  startScreen(SCREEN, OLD_SCRIPT, start);

  const again = swapIn();
  startScreen(SCREEN, OLD_SCRIPT, start);

  expect(start).toHaveBeenCalledTimes(2);
  expect(start).toHaveBeenLastCalledWith(again);
});

it('그 화면이 문서에 없으면 아무것도 띄우지 않는다', () => {
  const start = vi.fn();

  startScreen(SCREEN, OLD_SCRIPT, start);

  expect(start).not.toHaveBeenCalled();
});

it('옛 스크립트가 남아 있는 탭이면 띄우지 않고 화면을 새로 읽는다', () => {
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => {});
  vi.stubGlobal(OLD_SCRIPT, {});
  onTestFinished(() => { reload.mockRestore(); vi.unstubAllGlobals(); });
  const root = swapIn();
  const start = vi.fn();

  startScreen(SCREEN, OLD_SCRIPT, start);

  expect(reload).toHaveBeenCalledTimes(1);
  expect(start).not.toHaveBeenCalled();
  expect(root.dataset.started).toBeUndefined();
});

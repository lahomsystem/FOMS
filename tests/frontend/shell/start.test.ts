/** 화면을 한 번만 띄우는 시작 함수. 옛 화면에는 없던 코드라 새 코드만 본다. */

import { expect, it, onTestFinished, vi } from 'vitest';
import { offer } from '../../../frontend/shell/hub';
import { firstLoaded, startScreen } from '../../../frontend/shell/start';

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

/** 셸이 그 주소의 스크립트를 돌리는 모습. */
function runScript(src: string, name: string, made: string): string {
  const script = Object.assign(document.createElement('script'), { src });
  const running = vi.spyOn(document, 'currentScript', 'get').mockReturnValue(script);
  const used = firstLoaded(name, made);
  running.mockRestore();
  return used;
}

it('같은 파일이 다시 돌면 처음 실린 것이 계속 일한다', () => {
  expect(runScript('/static/dist/a.js?v=1', 'kept-same', '첫째')).toBe('첫째');
  expect(runScript('/static/dist/a.js?v=1', 'kept-same', '둘째')).toBe('첫째');
  expect(runScript('/static/dist/a.js?v=1', 'kept-other', '다른 화면')).toBe('다른 화면');
});

it('배포로 파일이 바뀌면 새로 실린 것으로 갈아탄다', () => {
  runScript('/static/dist/b.js?v=1', 'kept-new', '옛 판');

  expect(runScript('/static/dist/b.js?v=2', 'kept-new', '새 판')).toBe('새 판');
  expect(runScript('/static/dist/b.js?v=2', 'kept-new', '새 판 다시')).toBe('새 판');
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

/** 새로 읽기를 막아 두고 몇 번 불렀는지 센다. */
function watchReload() {
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => {});
  onTestFinished(() => {
    reload.mockRestore();
    Reflect.deleteProperty(window, OLD_SCRIPT);
    Reflect.deleteProperty(window, 'fomsHub');
  });
  return reload;
}

const offerOldName = () => offer(OLD_SCRIPT, vi.fn(), { forOldScripts: true });

it('새 코드가 옛 이름으로 내놓은 것은 옛 스크립트로 보지 않는다', () => {
  const reload = watchReload();
  const start = vi.fn(offerOldName);
  offerOldName();
  swapIn();
  startScreen(SCREEN, OLD_SCRIPT, start);
  swapIn();
  startScreen(SCREEN, OLD_SCRIPT, start);

  expect(start).toHaveBeenCalledTimes(2);
  expect(reload).not.toHaveBeenCalled();
});

it.each([
  ['먼저 돈', () => { Reflect.set(window, OLD_SCRIPT, {}); offerOldName(); offerOldName(); }],
  ['나중에 돈', () => { offerOldName(); Reflect.set(window, OLD_SCRIPT, {}); }],
])('옛 이름으로 내놓았어도 %s 옛 스크립트가 있으면 새로 읽는다', (_when, run) => {
  const reload = watchReload();
  run();
  swapIn();
  const start = vi.fn();

  startScreen(SCREEN, OLD_SCRIPT, start);

  expect(reload).toHaveBeenCalledTimes(1);
  expect(start).not.toHaveBeenCalled();
});

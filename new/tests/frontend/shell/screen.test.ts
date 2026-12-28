/** 화면을 떠나면 그 화면이 달아 둔 이벤트도 거두는지 본다. */

import { expect, it, onTestFinished, vi } from 'vitest';
import { announceChange, listenWhileShown, stopWhenRemoved } from '../../../frontend/shell/screen';

const MAIN_SWAPPED = 'foms:main-content-swapped';
const FRAGMENT_SWAPPED = 'foms:erp-shell-fragment-swapped';

function showScreen(): HTMLElement {
  const root = document.createElement('section');
  document.body.append(root);
  onTestFinished(() => {
    root.remove();
    document.dispatchEvent(new Event(MAIN_SWAPPED));
  });
  return root;
}

function listen(root: HTMLElement, onChanged = vi.fn(async () => undefined as void)) {
  const listeners = { onBack: vi.fn(), onResize: vi.fn(), onChanged, onSwapped: vi.fn() };
  listenWhileShown(root, listeners);
  return listeners;
}

const counts = (listeners: ReturnType<typeof listen>) => Object.values(listeners).map((listener) => listener.mock.calls.length);

async function fireAll(): Promise<void> {
  window.dispatchEvent(new Event('popstate'));
  window.dispatchEvent(new Event('resize'));
  await announceChange();
  document.dispatchEvent(new Event(MAIN_SWAPPED));
}

it('화면이 떠 있는 동안에는 셸이 신호를 보내도 계속 듣는다', async () => {
  const listeners = listen(showScreen());

  await fireAll();
  await fireAll();

  expect(counts(listeners)).toEqual([2, 2, 2, 2]);
});

it('화면이 갈리면 떠난 것까지 알리고 모두 그만 듣는다', async () => {
  const root = showScreen();
  const listeners = listen(root);
  root.remove();

  document.dispatchEvent(new Event(MAIN_SWAPPED));
  await fireAll();

  expect(counts(listeners)).toEqual([0, 0, 0, 1]);
});

it('바뀌었다고 알리면 목록을 다 받을 때까지 기다린다', async () => {
  let finish = (): void => undefined;
  listen(showScreen(), vi.fn(() => new Promise<void>((resolve) => { finish = resolve; })));
  const done = vi.fn();

  const announced = announceChange().then(done);
  await Promise.resolve();
  expect(done).not.toHaveBeenCalled();

  finish();
  await announced;
  expect(done).toHaveBeenCalledTimes(1);
});

it('듣는 화면이 없어도 알리기는 끝난다', async () => {
  await expect(announceChange()).resolves.toBeUndefined();
});

it.each([MAIN_SWAPPED, FRAGMENT_SWAPPED])('%s 때 화면이 없어졌으면 한 번만 멈춘다', (signal) => {
  const root = showScreen();
  const stops = [vi.fn(), vi.fn()];
  stopWhenRemoved(root, stops);

  document.dispatchEvent(new Event(signal));
  expect(stops.map((stop) => stop.mock.calls.length)).toEqual([0, 0]);

  root.remove();
  document.dispatchEvent(new Event(signal));
  document.dispatchEvent(new Event(MAIN_SWAPPED));
  document.dispatchEvent(new Event(FRAGMENT_SWAPPED));
  expect(stops.map((stop) => stop.mock.calls.length)).toEqual([1, 1]);
});

it('한 화면이 목록을 못 받아도 부른 쪽에는 던지지 않고, 나머지는 끝까지 기다린다', async () => {
  const logged = vi.spyOn(console, 'error').mockImplementation(() => {});
  onTestFinished(() => logged.mockRestore());
  const broken = new Error('연결이 끊겼습니다');
  let finish = (): void => undefined;
  listen(showScreen(), vi.fn(async () => { throw broken; }));
  listen(showScreen(), vi.fn(() => new Promise<void>((resolve) => { finish = resolve; })));
  const done = vi.fn();

  const announced = announceChange().then(done);
  await new Promise((resolve) => { setTimeout(resolve); });
  expect(done).not.toHaveBeenCalled();

  finish();
  await announced;
  expect(logged.mock.calls[0]).toContain(broken);
});

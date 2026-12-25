/** 구역 사이에 내놓고 찾기. 화면마다 따로 묶인 스크립트처럼 모듈을 두 번 따로 싣고 본다. */

import { beforeEach, expect, it, onTestFinished, vi } from 'vitest';

const NAME = 'FomsAsFinishAsk';
type Hub = typeof import('../../../frontend/shell/hub');

let giver: Hub;
let taker: Hub;

async function loadApart(): Promise<Hub> {
  vi.resetModules();
  return import('../../../frontend/shell/hub');
}

beforeEach(async () => {
  Reflect.deleteProperty(window, 'fomsHub');
  Reflect.deleteProperty(window, NAME);
  [giver, taker] = [await loadApart(), await loadApart()];
});

it('다른 묶음이 내놓은 것을 찾는다', () => {
  const finish = vi.fn();
  giver.offer(NAME, finish);

  expect(taker.ask(NAME)).toBe(finish);
});

it('아무도 내놓지 않았으면 null 이다', () => {
  expect(taker.ask(NAME)).toBeNull();
});

it('화면이 다시 떠서 또 내놓으면 새것을 준다', () => {
  giver.offer(NAME, 'first');
  giver.offer(NAME, 'second');

  expect(taker.ask(NAME)).toBe('second');
});

it('옛 스크립트가 걸어 둔 것도 찾지만, 새로 내놓은 것이 먼저다', () => {
  Reflect.set(window, NAME, 'old');
  expect(taker.ask(NAME)).toBe('old');

  giver.offer(NAME, 'new');
  expect(taker.ask(NAME)).toBe('new');
});

it('옛 스크립트도 부른다고 할 때만 옛 이름으로 window 에 건다', () => {
  giver.offer(NAME, 'new');
  expect(Reflect.has(window, NAME)).toBe(false);

  giver.offer(NAME, 'new', { forOldScripts: true });
  expect(Reflect.get(window, NAME)).toBe('new');
});

it('이미 있으면 바로 부르고, 다시 내놓아도 또 부르지 않는다', () => {
  const listener = vi.fn();
  giver.offer(NAME, 'ready');
  taker.whenOffered(NAME, listener);
  giver.offer(NAME, 'again');

  expect(listener.mock.calls).toEqual([['ready']]);
});

it('나중에 내놓으면 그때 한 번 부르고, 다른 이름에는 부르지 않는다', () => {
  const listener = vi.fn();
  taker.whenOffered(NAME, listener);
  giver.offer('Other', 'other');
  expect(listener).not.toHaveBeenCalled();

  giver.offer(NAME, 'late');
  giver.offer(NAME, 'again');
  expect(listener.mock.calls).toEqual([['late']]);
});

it('그만 기다리면 나중에 내놓아도 부르지 않는다', () => {
  const listener = vi.fn();
  taker.whenOffered(NAME, listener)();
  giver.offer(NAME, 'late');

  expect(listener).not.toHaveBeenCalled();
});

it('이름이 같은 화면 요소나 브라우저가 가진 함수는 내놓은 것이 아니다', () => {
  document.body.innerHTML = `<div id="${NAME}"></div>`;
  onTestFinished(() => { document.body.innerHTML = ''; });
  vi.stubGlobal('scrollBy', Math.max);
  onTestFinished(() => { vi.unstubAllGlobals(); });

  expect(taker.ask(NAME)).toBeNull();
  expect(taker.ask('scrollBy')).toBeNull();
  expect(taker.ask('parseInt')).toBeNull();
  expect(taker.ask('Math')).toBeNull();
});

it.each([
  ['bind 로 만든 함수', { value: Math.max.bind(null, 1) }, true],
  ['읽을 때마다 정해 주는 것', { get: () => 'old' }, true],
  ['브라우저가 읽을 때 정해 주는 것', { get: Math.random }, false],
])('window 에 걸린 %s 을 가려낸다', (_what, property, found) => {
  Object.defineProperty(window, NAME, { ...property, configurable: true, enumerable: true });

  expect(taker.ask(NAME) !== null).toBe(found);
});

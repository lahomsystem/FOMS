/** 소켓과 종 듣기. */

import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { onBadge, onNotification } from '../../../frontend/shell/live';
import { stopWhenRemoved } from '../../../frontend/shell/screen';

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

/** 공용 머리의 소켓. `push` 로 알림을 보낸다. */
function openSocket() {
  type Listener = (note: object) => void;
  let listeners: [string, Listener][] = [];
  vi.stubGlobal('__appSocket', {
    on(name: string, listener: Listener) { listeners.push([name, listener]); },
    off(name: string, listener: Listener) { listeners = listeners.filter(([n, l]) => n !== name || l !== listener); },
  });
  return { push: (note: object) => listeners.forEach(([name, listener]) => { if (name === 'erp_notification') listener(note); }) };
}

/** 공용 머리의 종. 듣기 시작하면 지금 숫자를 바로 알려 주고, 그만 듣는 함수를 돌려준다. */
function hangBell() {
  const listeners = new Map<unknown, (count: number) => void>();
  vi.stubGlobal('FOMSNotificationBadge', {
    subscribe(key: unknown, listener: (count: number) => void) {
      listeners.set(key, listener);
      listener(0);
      return () => { listeners.delete(key); };
    },
  });
  return { ring: (count: number) => listeners.forEach((listener) => listener(count)) };
}

it('소켓으로 온 알림을 그대로 넘긴다', () => {
  const socket = openSocket();
  const listener = vi.fn();
  onNotification(listener);

  socket.push({ notification_type: 'DRAWING_SENT' });

  expect(listener.mock.calls).toEqual([[{ notification_type: 'DRAWING_SENT' }]]);
});

it('소켓이 늦게 생겨도 듣는다', () => {
  const listener = vi.fn();
  onNotification(listener);
  vi.advanceTimersByTime(4000);
  const socket = openSocket();
  vi.advanceTimersByTime(1500);

  socket.push({});

  expect(listener).toHaveBeenCalledTimes(1);
});

it('소켓이 끝내 없으면 30초 뒤에 그만 찾는다', () => {
  onNotification(vi.fn());

  vi.advanceTimersByTime(28_500);
  expect(vi.getTimerCount()).toBe(1);
  vi.advanceTimersByTime(1500);
  expect(vi.getTimerCount()).toBe(0);
});

it('화면을 열 때 온 숫자 두 번은 빼고, 숫자가 늘었을 때만 부른다', () => {
  const bell = hangBell();
  const listener = vi.fn();
  onBadge(listener);

  bell.ring(5);
  expect(listener).not.toHaveBeenCalled();

  bell.ring(5);
  bell.ring(6);
  bell.ring(2);
  bell.ring(3);
  expect(listener.mock.calls).toEqual([[6], [3]]);
});

it('두 곳에서 함께 들어도 서로 지우지 않는다', () => {
  const bell = hangBell();
  const [one, other] = [vi.fn(), vi.fn()];
  onBadge(one);
  onBadge(other);

  bell.ring(0);
  bell.ring(1);

  expect([one, other].map((listener) => listener.mock.calls)).toEqual([[[1]], [[1]]]);
});

it('종이 없는 화면에서는 조용히 지나간다', () => {
  expect(() => onBadge(vi.fn())()).not.toThrow();
});

it('그만 들으면 그 뒤에 온 알림에는 부르지 않고, 다른 곳은 계속 듣는다', () => {
  const [socket, bell] = [openSocket(), hangBell()];
  const [gone, staying] = [vi.fn(), vi.fn()];
  const stops = [onNotification(gone), onBadge(gone)];
  onNotification(staying);
  onBadge(staying);
  bell.ring(0);

  stops.forEach((stop) => stop());
  socket.push({});
  bell.ring(1);

  expect(gone).not.toHaveBeenCalled();
  expect(staying.mock.calls).toEqual([[{}], [1]]);
});

it('소켓을 기다리다가 화면을 떠나면 더 기다리지 않는다', () => {
  const root = document.body.appendChild(document.createElement('main'));
  const listener = vi.fn();
  stopWhenRemoved(root, [onNotification(listener)]);
  vi.advanceTimersByTime(3000);

  root.remove();
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));

  expect(vi.getTimerCount()).toBe(0);
  const socket = openSocket();
  vi.advanceTimersByTime(30_000);
  socket.push({});
  expect(listener).not.toHaveBeenCalled();
});

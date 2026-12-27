import { beforeEach, expect, it, vi } from 'vitest';
import { closeByPull } from '../../../frontend/my_tasks/phone/pull';

let panel: HTMLElement;
let list: HTMLElement;
let onClose: ReturnType<typeof vi.fn<() => void>>;

beforeEach(() => {
  vi.useFakeTimers();
  document.body.innerHTML = '<section><header>머리</header><div><p>줄</p></div></section>';
  panel = document.querySelector('section')!;
  list = document.querySelector('div')!;
  onClose = vi.fn<() => void>();
  closeByPull(panel, list, onClose);
});

function touch(target: Element, type: string, y: number, at: number, x = 0): Event {
  const event = new Event(type, { bubbles: true, cancelable: true });
  Object.defineProperties(event, { touches: { value: type === 'touchend' ? [] : [{ clientX: x, clientY: y }] }, timeStamp: { value: at } });
  target.dispatchEvent(event);
  return event;
}

/** `down` 만큼 `ms` 동안 고르게 쓸어내리고 놓는다. */
function pull(target: Element, down: number, ms: number, aside = 0): Event {
  touch(target, 'touchstart', 0, 0);
  touch(target, 'touchmove', down / 2, ms / 2, aside / 2);
  const last = touch(target, 'touchmove', down, ms, aside);
  touch(target, 'touchend', down, ms);
  vi.advanceTimersByTime(300);
  return last;
}

const head = () => document.querySelector('header')!;
const row = () => document.querySelector('p')!;

it('머리나 맨 위 목록을 쓸어내리면 닫힌다', () => {
  expect(pull(head(), 200, 1000).defaultPrevented).toBe(true);
  expect(onClose).toHaveBeenCalledTimes(1);
  panel.classList.remove('is-pulled', 'is-leaving');
  pull(row(), 200, 1000);
  expect(onClose).toHaveBeenCalledTimes(2);
});

it('짧아도 빠르게 튕기면 닫히고, 천천히 조금 내리면 제자리로 돌아간다', () => {
  pull(head(), 60, 600);
  expect(onClose).not.toHaveBeenCalled();
  expect([panel.className, panel.style.getPropertyValue('--mytask-pull')]).toEqual(['', '']);
  pull(head(), 60, 60);
  expect(onClose).toHaveBeenCalledTimes(1);
});

it('목록을 내려 본 뒤이거나, 위나 옆으로 밀면 창은 그대로다', () => {
  expect(pull(row(), -200, 300).defaultPrevented).toBe(false);
  expect(pull(row(), 100, 300, 200).defaultPrevented).toBe(false);
  list.scrollTop = 40;
  expect(pull(row(), 200, 300).defaultPrevented).toBe(false);
  expect(onClose).not.toHaveBeenCalled();
});

it('쓸어내리는 사이에 목록이 다시 그려져도 닫힌다', () => {
  const held = row();
  touch(held, 'touchstart', 0, 0);
  touch(held, 'touchmove', 80, 200);
  list.innerHTML = '<p>새 줄</p>';
  touch(held, 'touchmove', 200, 600);
  touch(held, 'touchend', 200, 600);
  vi.advanceTimersByTime(300);
  expect(onClose).toHaveBeenCalledTimes(1);
});

it('내려가는 사이에 이미 닫혔으면 또 닫지 않는다', () => {
  touch(head(), 'touchstart', 0, 0);
  touch(head(), 'touchmove', 200, 600);
  touch(head(), 'touchend', 200, 600);
  panel.remove();
  vi.advanceTimersByTime(300);
  expect(onClose).not.toHaveBeenCalled();
});

/**
 * 날짜 칸에서 날을 다 고른 때를 알린다.
 * 자판으로 치는 동안에는 숫자 하나마다 값이 바뀌어 엉뚱한 날이 되고, 아이폰은 달력을 넘겨 보는 동안에도 바뀌었다고 알린다.
 * 이런 때는 칸을 떠나거나 Enter 를 누를 때까지 기다린다.
 */
import { tellMissed } from '../lib/board';

const VALUE_KEYS = /^(?:\d|ArrowUp|ArrowDown|Backspace|Delete)$/;

/** 아이패드는 맥이라고 알리므로 손가락으로 누르는 맥이면 아이패드로 본다. */
const isApple = /iP(?:hone|ad|od)/.test(navigator.userAgent)
  || (navigator.userAgent.includes('Macintosh') && navigator.maxTouchPoints > 1);

function dayInput(target: EventTarget | null): HTMLInputElement | null {
  return target instanceof HTMLInputElement && target.dataset.mytaskDate !== undefined ? target : null;
}

export function watchDays(onPicked: (input: HTMLInputElement) => void): void {
  let isTyping = false;
  let changed: HTMLInputElement | null = null;

  const pick = (input: HTMLInputElement) => {
    changed = null;
    isTyping = false;
    if (input.isConnected) onPicked(input);
  };

  document.addEventListener('keydown', (event) => {
    const input = dayInput(event.target);
    if (!input) return;
    if (event.key === 'Enter' && changed === input) {
      event.preventDefault();
      pick(input);
    } else if (VALUE_KEYS.test(event.key) && !event.altKey) isTyping = true;
  });
  document.addEventListener('pointerdown', () => { isTyping = false; }, true);
  document.addEventListener('change', ({ target }) => {
    const input = dayInput(target);
    if (!input) return;
    changed = input;
    if (!isTyping && !isApple) pick(input);
  });
  document.addEventListener('focusout', ({ target }) => {
    const input = dayInput(target);
    // 다른 창에 다녀오는 것은 칸을 떠난 것이 아니다.
    if (!input || !document.hasFocus()) return;
    window.setTimeout(() => {
      if (changed === input) pick(input);
      tellMissed();
    }, 0);
  });
}

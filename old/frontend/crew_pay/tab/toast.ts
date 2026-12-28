/** 화면 아래에 잠깐 떴다 사라지는 알림. */

import { need } from './dom';

const SHOWN_MS = 4200;
const timers = new WeakMap<HTMLElement, number>();

export function toast(root: HTMLElement, text: string): void {
  const box = need(root, 'toast');
  box.textContent = text;
  box.hidden = !text;
  window.clearTimeout(timers.get(box));
  timers.set(box, window.setTimeout(() => { box.hidden = true; }, SHOWN_MS));
}

/** 도면 카드의 확인 창에서 자주 만지는 자리. */

import { root } from '../lib/home';

/** 읽기만 하는 사람의 화면에는 없다. 그때는 `startModal` 이 아무것도 시작하지 않는다. */
export const box = root?.querySelector<HTMLElement>('[data-pp-modal]') as HTMLElement;

export const part = <E extends HTMLElement = HTMLElement>(selector: string): E => box.querySelector<E>(selector) as E;

export const parts = <E extends HTMLElement = HTMLElement>(selector: string): E[] => Array.from(box.querySelectorAll<E>(selector));

/** 창의 글이 바뀌거나 닫힐 때마다 는다. 늦게 온 답을 버릴 때 견준다. */
let turn = 0;
export const turnNow = (): number => turn;
export function nextTurn(): void {
  turn += 1;
}

export function setText(selector: string, text?: string | null): void {
  const node = part(selector);
  node.textContent = text || '';
  node.hidden = !text;
}

/** 아래 줄의 실행 단추. 고르는 단추에도 `data-pp-modal-run` 이 있어 아래 줄에서만 찾는다. */
export const runButton = (): HTMLButtonElement => part<HTMLButtonElement>('.foms-prod-change-modal__foot [data-pp-modal-run]');

/** `disabled` 가 아니라 `aria-disabled` 로 막는다. 누른 것을 받는 쪽이 `pending.locked` 를 보고 거른다. */
export function lockRun(locked: boolean): void {
  if (locked) runButton().setAttribute('aria-disabled', 'true');
  else runButton().removeAttribute('aria-disabled');
}

export const closeButton = (): HTMLButtonElement => part<HTMLButtonElement>('[data-pp-modal-close]');

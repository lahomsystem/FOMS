/** '내 공정' 왼쪽 날짜 띠로 카드를 거른다. 받아 둔 카드를 가리기만 하고 서버에 묻지 않는다. */

import { attr } from '../lib/dom';
import { root } from '../lib/home';

const HIDDEN = 'fpf-off';

export let picked = 'all';

const shownIn = (box: Element): number => box.querySelectorAll(`[data-pp-card]:not(.${HIDDEN})`).length;

function pressDay(screen: Element): void {
  screen.querySelectorAll('[data-flow-day]').forEach((button) => {
    const on = attr(button, 'data-flow-day') === picked;
    button.classList.toggle('is-on', on);
    button.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
}

/** 카드가 다 가려진 묶음은 제목까지 숨긴다. 오늘 끝낸 묶음은 숫자만 고친다. */
function tidyGroups(screen: Element): void {
  screen.querySelectorAll<HTMLElement>('[data-flow-group="order"], [data-flow-group="day"]').forEach((group) => { group.hidden = !shownIn(group); });
  const done = screen.querySelector('[data-flow-done]');
  const doneCount = screen.querySelector('[data-flow-done-n]');
  if (done && doneCount) doneCount.textContent = String(shownIn(done));
  const empty = screen.querySelector<HTMLElement>('[data-flow-empty]');
  if (empty) empty.hidden = [...screen.querySelectorAll<HTMLElement>('[data-flow-group="day"]')].some((group) => !group.hidden);
}

export function filterDay(key: string): void {
  const screen = root.querySelector('[data-flow-screen="mine"]');
  if (!screen) return;
  picked = key || 'all';
  pressDay(screen);
  screen.querySelectorAll('[data-pp-card]').forEach((card) => {
    card.classList.toggle(HIDDEN, picked !== 'all' && attr(card, 'data-day') !== picked);
  });
  tidyGroups(screen);
}

export function listenToDays(): void {
  root.addEventListener('click', (event) => {
    const row = (event.target as Element).closest('[data-flow-day]');
    if (row) filterDay(attr(row, 'data-flow-day'));
  });
}

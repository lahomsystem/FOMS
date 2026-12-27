/** 막힌 까닭과 안내를 보여 주는 말풍선. 한 번에 하나만 연다. */

import { attr, el } from '../lib/dom';

/** 말풍선이 열린 카드는 새로 받은 내용으로 고쳐 그리지 않으므로 오래 열어 두지 않는다. */
const OPEN_MS = 6000;

let opened: HTMLElement | null = null;
let closing = 0;

export function hideWhy(): void {
  window.clearTimeout(closing);
  if (!opened) return;
  opened.hidden = true;
  opened.textContent = '';
  opened = null;
}

function show(bubble: HTMLElement, text: string): void {
  hideWhy();
  bubble.textContent = text;
  bubble.hidden = !text;
  if (!text) return;
  opened = bubble;
  closing = window.setTimeout(hideWhy, OPEN_MS);
}

function addNotice(picture: Element): HTMLElement {
  const bubble = el('span', 'pp-notice');
  bubble.setAttribute('data-pp-notice', '');
  bubble.setAttribute('role', 'status');
  // 그림 칸 안에 있어 누름을 막지 않으면 도면이 열린다.
  bubble.addEventListener('click', (event) => {
    event.stopPropagation();
    event.preventDefault();
    hideWhy();
  });
  picture.appendChild(bubble);
  return bubble;
}

/** 거의 같이 눌러 남이 먼저 시작했을 때, 서버가 준 글을 그림 칸 위에 띄운다. */
export function showNotice(card: Element | null, text: string): void {
  const picture = card?.querySelector('.pp-img');
  if (!picture || !text) return;
  show(picture.querySelector<HTMLElement>('[data-pp-notice]') ?? addNotice(picture), text);
}

/** 막힌 단추의 까닭을 연다. 이미 열려 있으면 닫는다. */
export function toggleWhy(button: Element): void {
  const card = button.closest('[data-pp-card], [data-pp-away], [data-pp-elsewhere]');
  const bubble = card?.querySelector<HTMLElement>('.pp-why');
  if (!bubble) return;
  if (opened === bubble) hideWhy();
  else show(bubble, attr(button, 'data-pp-why'));
}

/** 말풍선이 열린 카드인지. */
export const hasOpenWhy = (card: Element): boolean => !!opened && card.contains(opened);

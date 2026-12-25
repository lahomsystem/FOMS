/** 공정 줄 옆에 고른 주문의 판을 보이고, 판이 아직 없으면 그 자리에 까닭을 적는다. */

import { attr } from '../lib/dom';
import { sheetPage } from '../lib/sheet-links';
import { T } from '../lib/words';
import { OFFLINE } from '../lib/write';

const PANE = 'data-foms-step-pane';
const GONE = '이 주문은 그사이 다른 공정으로 옮겨졌어요. [다시 받기]를 눌러 주세요.';

/** 판 자리의 사정. 빈 글이면 판이 있어 적을 것이 없고, `gone` 은 주문이 다른 공정으로 옮겨 간 것이다. */
export type Wait = '' | 'load' | 'bad' | 'gone';

const panes = (queue: Element): HTMLElement[] => Array.from(queue.querySelectorAll<HTMLElement>(`[${PANE}]`));

export const hasPane = (queue: Element, id: string): boolean => panes(queue).some((pane) => attr(pane, PANE) === id);

export function showPane(queue: Element, id: string): void {
  for (const pane of panes(queue)) pane.hidden = attr(pane, PANE) !== id;
}

function waitText(state: Wait): string {
  if (state === 'gone') return GONE;
  return state === 'bad' ? OFFLINE : '받는 중이에요…';
}

export function setWait(queue: Element, state: Wait): void {
  const box = queue.querySelector<HTMLElement>('[data-foms-step-wait]');
  if (!box) return;
  const failed = state === 'bad' || state === 'gone';
  box.hidden = !state;
  box.classList.toggle('is-bad', failed);
  box.setAttribute('data-state', state);
  const text = box.querySelector('[data-foms-step-wait-text]');
  if (text) text.textContent = T(waitText(state));
  const retry = box.querySelector<HTMLElement>('[data-foms-step-retry]');
  if (!retry) return;
  retry.hidden = !failed;
  retry.textContent = T(state === 'gone' ? '다시 받기' : '다시 해 보기');
}

export const isGone = (queue: Element): boolean => (
  queue.querySelector('[data-foms-step-wait]')?.getAttribute('data-state') === 'gone');

/** 서버가 보낸 판을 끼운다. 다른 주문의 판이거나 비었으면 던진다. */
export function addPane(queue: Element, id: string, html: string): void {
  const template = document.createElement('template');
  template.innerHTML = html;
  const pane = template.content.querySelector(`[${PANE}]`);
  if (!pane || attr(pane, PANE) !== id) throw new Error('panel body');
  if (!hasPane(queue, id)) queue.querySelector('[data-foms-step-panes]')?.insertBefore(pane, queue.querySelector('[data-foms-step-wait]'));
  sheetPage()?.init(); // 판의 [불량] 단추는 작업 시트가 맡는다.
}

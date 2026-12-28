/** 날짜 탭에서 하루치 목록을 끼우고 보이고 숨긴다. 한 번 받은 날은 남겨 두어 다시 누르면 바로 보인다. */

import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { T } from '../lib/words';

const DAY = 'data-foms-home-daypane';

const panes = (): HTMLElement[] => Array.from(root.querySelectorAll<HTMLElement>(`[${DAY}]`));
const box = (): Element | null => root.querySelector('[data-foms-home-panes]');

export const hasPane = (day: string): boolean => panes().some((pane) => attr(pane, DAY) === day);

/** 그날 것만 보인다. 빈 글이면 모두 숨긴다. */
export function showPane(day: string): void {
  for (const pane of panes()) pane.hidden = attr(pane, DAY) !== day;
}

/** 서버가 보낸 하루치 목록을 끼운다. 다른 날 것이거나 비었으면 던진다. */
export function addPane(day: string, html: string): void {
  const template = document.createElement('template');
  template.innerHTML = html;
  const pane = template.content.querySelector(`[${DAY}]`);
  if (!pane || attr(pane, DAY) !== day) throw new Error('day pane');
  if (!hasPane(day)) box()?.appendChild(pane);
}

export function setBusy(busy: boolean, failure = ''): void {
  const holder = box();
  holder?.classList.toggle('is-loading', busy);
  holder?.setAttribute('aria-busy', String(busy));
  const loading = root.querySelector<HTMLElement>('[data-foms-home-dayload]');
  if (loading) loading.hidden = !busy;
  const error = root.querySelector<HTMLElement>('[data-foms-home-dayerr]');
  if (!error) return;
  error.textContent = failure && T(failure);
  error.hidden = !failure;
}

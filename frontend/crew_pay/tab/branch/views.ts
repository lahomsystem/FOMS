/** 지사 내역 표에서 실측만, 또는 시공과 AS 만 보는 단추. */

import { add, make } from '../dom';
import { textButton } from '../panel/small-table';
import type { State, Tab } from '../state';
import type { Person } from '../types';

type View = State['branchView'];

/** 묶음마다 붙는 이름표. 값은 measure · install · monthly 다. */
export const PART = 'data-ipb-part';
const VIEW = 'data-ipb-view';
const VIEWS: readonly (readonly [View, string])[] = [['all', '모두'], ['measure', '실측만'], ['install', '시공 · AS만']];

/** 고른 보기는 다른 달이나 다른 지사를 열어도 그대로 둔다. */
export function viewBar(tab: Tab, { worker, branch }: Person, table: HTMLElement): HTMLElement {
  const bar = make('div', 's-ipb-views');
  const pick = (view: View): void => {
    tab.state.branchView = view;
    for (const button of bar.querySelectorAll(`[${VIEW}]`)) button.setAttribute('aria-pressed', String(button.getAttribute(VIEW) === view));
    for (const part of table.querySelectorAll<HTMLElement>(`[${PART}]`)) part.hidden = view !== 'all' && part.getAttribute(PART) !== view;
  };
  bar.setAttribute('role', 'group');
  bar.setAttribute('aria-label', '보기');
  add(bar, ...VIEWS.map(([view, text]) => {
    const button = textButton('s-ipb-view', text, () => pick(view));
    button.setAttribute(VIEW, view);
    return button;
  }));
  if (branch?.rule) add(bar, add(make('span', 's-ipp-push'), textButton('s-ipp-btn', '거점 · 요금 기준', () => tab.parts.settings.open(worker))));
  pick(tab.state.branchView);
  return bar;
}

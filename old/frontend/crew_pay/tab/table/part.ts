/** 사람별 표. 달과 해에 따라 머리를 바꿔 끼운다. */

import { need } from '../dom';
import type { Parts } from '../parts';
import type { Tab } from '../state';
import { drawMonth, markOpen } from './rows';
import { drawYear, yearHead } from './year-rows';

export function tablePart(tab: Tab): Parts['table'] {
  const { grid } = tab.boxes;
  // 달의 머리에는 다른 조각이 글을 바꾸는 칸이 있어, 새로 만들지 않고 떼었다가 그대로 다시 끼운다.
  const monthHead = need(grid, 'units-head').closest('tr') as HTMLTableRowElement;
  let head = monthHead;
  const showHead = (next: HTMLTableRowElement): void => {
    grid.classList.toggle('s-ip-grid--year', next !== monthHead);
    if (next !== head) head.replaceWith(next);
    head = next;
  };
  return {
    drawMonth: () => {
      showHead(monthHead);
      drawMonth(tab);
    },
    drawYear: () => {
      showHead(yearHead(tab));
      drawYear(tab);
    },
    markOpen: () => markOpen(tab),
  };
}

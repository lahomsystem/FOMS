/** 화면 틀에서 일어나는 일을 지켜본다. 틀은 열린 탭과 고른 기간을 자기 속성에 적어 둔다. */

import { activeTab } from '../shell/tabs';
import type { Board } from './board';

const RESIZE_WAIT_MS = 140;
const ACTIVE_TAB = 'data-settlement-active-tab';
const DATE_RANGE = 'data-settlement-date-range';

function watchAttribute(shell: HTMLElement, name: string, onChange: () => void): () => void {
  const observer = new MutationObserver(onChange);
  observer.observe(shell, { attributes: true, attributeFilter: [name] });
  return () => observer.disconnect();
}

/** 폭이 바뀌면 그래프만 다시 그린다. 펼쳐 둔 장부는 건드리지 않는다. */
function watchWidth(board: Board): () => void {
  let timer = 0;
  const observer = new ResizeObserver(() => {
    window.clearTimeout(timer);
    timer = window.setTimeout(board.redrawCharts, RESIZE_WAIT_MS);
  });
  for (const chart of board.charts) observer.observe(chart);
  return () => {
    observer.disconnect();
    window.clearTimeout(timer);
  };
}

/** 고른 기간을 따르고, 이 탭이 열릴 때 비로소 자료를 받는다. 지켜보기를 그만두는 함수들을 돌려준다. */
export function followShell(shell: HTMLElement, board: Board): (() => void)[] {
  const opened = (): void => {
    if (activeTab(shell) === 'channel') board.open();
  };
  const stops = [
    watchAttribute(shell, DATE_RANGE, () => {
      if (board.query.follow(shell)) board.rangeChanged();
    }),
    watchAttribute(shell, ACTIVE_TAB, opened),
    watchWidth(board),
  ];
  opened();
  return stops;
}

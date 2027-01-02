/** 받은 자료로 탭을 그린다. 자리마다 그 조각을 부른다. */

import { syncAddress } from './address';
import { slot } from './dom';
import type { Tab } from './state';
import { markWaiting } from './waiting';

const CLOSED = '마감한 달입니다. 마감 때 굳힌 금액을 보여 드립니다.';
/** 한 해를 볼 때 숨기는 단추. */
const MONTH_ONLY = `${slot('view')}, [data-settlement-ip-act="excel"]`;

type Shown = 'loading' | 'empty' | 'content';

/** 불러오는 중 · 빈 화면 · 표 가운데 하나만 보인다. */
export function show({ boxes }: Tab, shown: Shown, emptyText = ''): void {
  boxes.loading.hidden = shown !== 'loading';
  boxes.empty.hidden = shown !== 'empty';
  boxes.content.hidden = shown !== 'content';
  if (shown === 'empty') boxes.empty.textContent = emptyText;
}

function drawMessage({ boxes, state }: Tab): void {
  const text = state.mode !== 'year' && state.data?.closed ? CLOSED : '';
  boxes.message.textContent = text;
  boxes.message.hidden = !text;
}

/** 표만 다시 그린다. 이름 찾기와 보기를 바꿨을 때 쓴다. */
export function drawTable(tab: Tab): void {
  syncAddress(tab);
  if (!tab.state.shown) return;
  if (tab.state.mode === 'year') tab.parts.table.drawYear();
  else tab.parts.table.drawMonth();
  markWaiting(tab);
}

/** 숫자 칸부터 내역 창까지 모두 다시 그린다. */
export function drawAll(tab: Tab): void {
  const { parts, root, state } = tab;
  const isYear = state.mode === 'year';
  syncAddress(tab);
  if (!state.shown) return;
  root.classList.toggle('is-ip-year', isYear);
  for (const button of root.querySelectorAll<HTMLElement>(MONTH_ONLY)) {
    (button.closest<HTMLElement>('.s-ip-seg') ?? button).hidden = isYear;
  }
  drawMessage(tab);
  parts.totals.draw();
  drawTable(tab);
  parts.closing.draw();
  if (!isYear && state.panelKey) parts.detail.draw();
}

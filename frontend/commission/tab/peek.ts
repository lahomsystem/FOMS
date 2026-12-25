/**
 * 도면 판: 품목 옆 [도면]을 누르면 표 오른쪽에 그 주문의 확정 도면이 열려, 도면을 보며 요율을 정한다.
 * 판의 요율 칸은 표의 요율 칸에 값을 옮겨 change 를 일으키기만 한다. 저장하는 길은 표의 칸 하나뿐이다.
 */

import { find, make } from '../lib/dom';
import { renderMix } from './mix';
import {
  currentRow, drawingsOf, markRow, nextWaiting, openBig, peekPart, rateInputInTable, renderDecide, renderSheet,
} from './peek-view';
import { rowOf, type Row, type Tab } from './state';
import { renderTotal } from './table';

const RATE_INPUT = 'data-settlement-cm-peek-rate-input';

/** 품목 칸의 [도면] 단추. 확정 도면이 없으면 단추도 없다. */
export function peekButton(row: Row): HTMLElement | null {
  const count = drawingsOf(row).length;
  if (!count) return null;
  const button = make('button', 's-cm-peek-btn', count > 1 ? `도면 ${count}` : '도면');
  button.type = 'button';
  button.setAttribute('data-settlement-cm-peek-open', String(row.order_id));
  button.setAttribute('aria-label', `${row.customer_name || ''} 도면 보기`);
  return button;
}

function fillHead(tab: Tab, row: Row): void {
  peekPart(tab, 'name').textContent = row.customer_name || '';
  peekPart(tab, 'sub').textContent = [
    row.construction_date ? `${row.construction_date} 시공` : '', row.product_summary || '',
  ].filter(Boolean).join(' · ');
  peekPart(tab, 'rate').textContent = '';
}

function peekOpen(tab: Tab, orderId: number | string, focusRate: boolean): void {
  const panel = find(tab.root, '[data-settlement-cm-peek]');
  const row = rowOf(tab, orderId);
  if (!row || !panel) return;
  const wasOpen = !!tab.state.peekId;
  tab.state.peekId = String(orderId);
  tab.state.peekSheet = 0;
  find(tab.root, '[data-settlement-cm-split]')?.classList.add('s-cm-split--open');
  panel.hidden = false;
  fillHead(tab, row);
  markRow(tab);
  renderSheet(tab);
  if (wasOpen) renderDecide(tab);
  else renderTotal(tab); // 합계 줄의 칸 수가 바뀌고, 이어서 판의 아래쪽도 그려진다
  const input = peekPart(tab, 'rate').querySelector('input');
  if (focusRate && input) {
    input.focus();
    input.select();
  }
}

export function peekClose(tab: Tab): void {
  const panel = find(tab.root, '[data-settlement-cm-peek]');
  if (!tab.state.peekId || !panel) return;
  tab.state.peekId = null;
  find(tab.root, '[data-settlement-cm-split]')?.classList.remove('s-cm-split--open');
  panel.hidden = true;
  markRow(tab);
  renderTotal(tab);
}

/** 줄이 바뀐 뒤(저장 · 다시 조회) 합계와 열린 판을 맞춘다. 그 주문이 표에서 빠졌으면 닫는다. */
export function peekSync(tab: Tab): void {
  renderMix(tab);
  if (!tab.state.peekId) return;
  if (!currentRow(tab)) {
    peekClose(tab);
    return;
  }
  renderDecide(tab);
}

/**
 * 판의 요율 값을 표 칸으로 옮긴다. 주문은 칸이 든 번호로 찾는다. Enter 로 다음 주문으로 넘어간 뒤
 * 앞 칸의 change 가 늦게 와도 새 주문에 그 값이 들어가지 않게 하려는 것이다.
 */
function commitRate(tab: Tab, input: HTMLInputElement): void {
  const row = rowOf(tab, input.getAttribute(RATE_INPUT) ?? '');
  const target = row && rateInputInTable(tab, row);
  if (!target || target.value === input.value) return;
  target.value = input.value;
  target.dispatchEvent(new Event('change', { bubbles: true }));
}

function openNextWaiting(tab: Tab): void {
  const after = nextWaiting(tab);
  if (after) peekOpen(tab, after.order_id, true);
}

function openPrevious(tab: Tab): void {
  const current = currentRow(tab);
  const at = current ? tab.state.rows.indexOf(current) : -1;
  const before = tab.state.rows[at - 1];
  if (before) peekOpen(tab, before.order_id, true);
}

/** 판이 열린 동안에만 듣는 단추들. */
function onPanelClick(tab: Tab, hit: (name: string) => Element | null): void {
  const sheet = hit('sheet');
  if (sheet) {
    tab.state.peekSheet = Number(sheet.getAttribute('data-settlement-cm-peek-sheet')) || 0;
    renderSheet(tab);
    return;
  }
  if (hit('big')) openBig(tab);
  else if (hit('close')) peekClose(tab);
  else if (hit('prev')) openPrevious(tab);
  else if (hit('next')) openNextWaiting(tab);
}

function onClick(tab: Tab, event: Event): void {
  const target = event.target as Element;
  const hit = (name: string): Element | null =>
    (target.closest ? target.closest(`[data-settlement-cm-peek-${name}]`) : null);
  const opener = hit('open');
  if (opener) peekOpen(tab, opener.getAttribute('data-settlement-cm-peek-open') ?? '', true);
  else if (tab.state.peekId) onPanelClick(tab, hit);
}

function rateInputAt(event: Event): HTMLInputElement | null {
  const target = event.target as Partial<HTMLInputElement>;
  return target.hasAttribute?.call(target as HTMLInputElement, RATE_INPUT) ? (target as HTMLInputElement) : null;
}

export function bindPeek(tab: Tab): void {
  tab.root.addEventListener('click', (event) => onClick(tab, event));
  tab.root.addEventListener('change', (event) => {
    const input = rateInputAt(event);
    if (input) commitRate(tab, input);
  });
  tab.root.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.isComposing) return;
    const input = rateInputAt(event);
    if (!input) return;
    event.preventDefault();
    commitRate(tab, input);
    openNextWaiting(tab);
  });
}

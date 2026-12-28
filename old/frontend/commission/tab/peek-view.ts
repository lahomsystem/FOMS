/** 도면 판 안쪽: 도면 장과 아래의 금액 · 요율 칸을 그리고, 표에서 보고 있는 줄을 표시한다. */

import { find, make, need } from '../lib/dom';
import { ratePct, won } from './format';
import { rowOf, type Drawing, type Row, type Tab } from './state';
import { STATE_LABELS } from './words';

const IMAGE_NAME = /\.(png|jpe?g|gif|webp|bmp)$/i;

export function peekPart(tab: Tab, name: string): HTMLElement {
  return need(tab.root, `[data-settlement-cm-peek-${name}]`);
}

export function drawingsOf(row: Row | null): Drawing[] {
  return row && Array.isArray(row.drawings) ? row.drawings : [];
}

export function currentRow(tab: Tab): Row | null {
  return tab.state.peekId ? rowOf(tab, tab.state.peekId) : null;
}

/** 지금 줄 뒤에서 처음 만나는 "요율 정해 주세요" 줄. */
export function nextWaiting(tab: Tab): Row | null {
  const rows = tab.state.rows;
  const current = currentRow(tab);
  const at = current ? rows.indexOf(current) : -1;
  return rows.slice(at + 1).find((row) => row.state === 'WAIT_RATE') ?? null;
}

/** 큰 사진 창이 없으면 새 창으로 연다. */
export function openBig(tab: Tab): void {
  const list = drawingsOf(currentRow(tab));
  const at = Math.min(tab.state.peekSheet || 0, list.length - 1);
  if (!list.length) return;
  const viewer = window.GlobalImageViewer;
  if (viewer && typeof viewer.open === 'function') {
    viewer.open(list.map(({ view_url, download_url, filename, key }) => (
      { view_url, download_url, filename, key }
    )), at);
  } else {
    window.open(list[at]?.view_url, '_blank', 'noopener');
  }
}

function sheetChip(drawing: Drawing, index: number, at: number): HTMLButtonElement {
  const chip = make('button', 's-ops-chip', `도면 ${index + 1}`);
  chip.type = 'button';
  chip.title = drawing.filename || '';
  chip.setAttribute('aria-pressed', String(index === at));
  chip.setAttribute('data-settlement-cm-peek-sheet', String(index));
  return chip;
}

function paperOf(drawing: Drawing): HTMLElement {
  if (drawing.is_image || IMAGE_NAME.test(drawing.filename || '')) {
    const image = make('img', 's-cm-peek-img');
    image.src = String(drawing.view_url);
    image.alt = drawing.filename || '도면';
    image.title = '누르면 큰 창으로 떠요';
    image.setAttribute('data-settlement-cm-peek-big', '1');
    return image;
  }
  const link = make('a', 's-ops-btn', `${drawing.filename || '도면'} 열기`);
  link.href = String(drawing.view_url);
  link.target = '_blank';
  link.rel = 'noopener';
  return link;
}

export function renderSheet(tab: Tab): void {
  const sheets = peekPart(tab, 'sheets');
  const paper = peekPart(tab, 'paper');
  const list = drawingsOf(currentRow(tab));
  const at = Math.min(tab.state.peekSheet || 0, Math.max(list.length - 1, 0));
  sheets.textContent = '';
  paper.textContent = '';
  sheets.hidden = list.length < 2;
  list.forEach((drawing, index) => sheets.append(sheetChip(drawing, index, at)));
  const shown = list[at];
  paper.append(shown ? paperOf(shown) : make('p', 's-cm-peek-none', '확정된 도면이 없어요.'));
}

/** 회계팀 지정 줄은 시공 완료 기준에서 요율을 적는 칸을 낸다. 칸은 어느 주문의 것인지 스스로 든다. */
function renderRate(tab: Tab, row: Row): void {
  const host = peekPart(tab, 'rate');
  const typing = host.querySelector('input');
  if (typing && typing === document.activeElement) return; // 치는 중인 칸은 다시 그리지 않는다
  host.textContent = '';
  if (row.deal_type === 'MANUAL' && tab.state.basis === 'completion') {
    const input = make('input', 's-cm-input s-cm-input--rate');
    input.type = 'text';
    input.inputMode = 'decimal';
    input.autocomplete = 'off';
    input.value = ratePct(row.rate_override_bp);
    input.setAttribute('aria-label', '요율(%)');
    input.setAttribute('data-settlement-cm-peek-rate-input', String(row.order_id));
    host.append(input, document.createTextNode(' %'));
  } else {
    const none = row.rate_bp === null || row.rate_bp === undefined;
    host.append(make('b', '', none ? '—' : `${ratePct(row.rate_bp)}%`));
  }
}

function feeText(row: Row): string {
  if (row.state === 'DONE') return won(row.commission);
  const label = STATE_LABELS[row.state ?? ''] || '';
  const known = row.state === 'FORECAST' && row.commission !== null && row.commission !== undefined;
  return known ? `${label} ${won(row.commission)}` : label;
}

function step(tab: Tab, name: 'prev' | 'next'): HTMLButtonElement {
  return need<HTMLButtonElement>(tab.root, `[data-settlement-cm-peek-${name}]`);
}

export function renderDecide(tab: Tab): void {
  const row = currentRow(tab);
  if (!row) return;
  peekPart(tab, 'price').textContent = won(row.shipping_price);
  peekPart(tab, 'cost').textContent = won(row.install_cost);
  renderRate(tab, row);
  const fee = peekPart(tab, 'fee');
  fee.textContent = feeText(row);
  fee.classList.toggle('s-cm-wait', row.state !== 'DONE' && row.state !== 'FORECAST');
  step(tab, 'prev').disabled = tab.state.rows.indexOf(row) <= 0;
  step(tab, 'next').disabled = !nextWaiting(tab);
}

export function markRow(tab: Tab): void {
  const id = String(tab.state.peekId || '');
  tab.els.rows.querySelectorAll('[data-settlement-cm-row]').forEach((line) => {
    line.classList.toggle('s-cm-row--on', !!id && line.getAttribute('data-settlement-cm-row') === id);
  });
}

export function rateInputInTable(tab: Tab, row: Row): HTMLInputElement | null {
  const line = find(tab.els.rows, `[data-settlement-cm-row="${String(row.order_id)}"]`);
  return line && find<HTMLInputElement>(line, '[data-settlement-cm-input="rate_override_bp"]');
}

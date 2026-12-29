/** 받은 도면 목록을 PC 창과 뒤에 있는 첫 화면 줄에 그린다. */

import { attr, el } from '../lib/dom';
import { type LogItem, type PartSheet, sheetParts } from '../lib/sheet-links';
import { OFFLINE } from '../lib/write';
import { box, canWrite, piece, root, setNote, state } from './sheet-page';
import { actButton, rowNode } from './sheet-row';

/** 서버에서 받은 답. 연결이 끊겼으면 `status` 가 0 이다. */
export interface Received<T> {
  status: number;
  data: T | null;
  error?: string;
}

export interface History {
  items?: LogItem[];
}

export function drawHead(sheet: PartSheet): void {
  const writable = canWrite();
  piece('title').textContent = `${sheet.label} · 도면 ${sheet.total}장`;
  piece('sub').textContent = [`${sheet.customer_name} #${sheet.order_id}`, sheet.hold].filter(Boolean).join(' · ');
  setNote('note', writable ? sheet.notice : '');
  setNote('start', writable ? sheet.start_note : '');
  const tools = piece('tools');
  tools.textContent = '';
  if (writable && sheet.hand_off) tools.append(actButton('모두 완료 취소', 'hand-off'));
  box.setAttribute('data-order-id', String(sheet.order_id));
  const { sheets, parts, keys, fix } = sheet;
  box.querySelector('[data-foms-sheet-parts]')?.setAttribute('data-foms-sheet-parts', JSON.stringify({ sheets, parts, keys, fix }));
}

/** 바뀐 줄만 새로 그린다. 그대로인 줄은 그림을 다시 받지 않게 둔다. */
export function drawRows(sheet: PartSheet): void {
  const list = piece('rows');
  const old = new Map(Array.from(list.children, (node) => [attr(node, 'data-key'), node]));
  const drawn = new Map(sheet.rows.map((row) => [row.key, `${JSON.stringify(row)}${canWrite()}`]));
  const nodes = sheet.rows.map((row) => {
    const kept = state.drawn.get(row.key) === drawn.get(row.key) ? old.get(row.key) : undefined;
    return kept ?? rowNode(row);
  });
  nodes.forEach((node, index) => {
    if (list.children[index] !== node) list.insertBefore(node, list.children[index] ?? null);
  });
  while (list.children.length > nodes.length) list.lastChild?.remove();
  state.drawn = drawn;
}

/** 바뀐 기록은 작업 시트와 같은 글로 그린다. 그 부품이 없으면 숨긴다. */
export function drawHistory(sheet: PartSheet, history: Received<History>): void {
  const list = piece('log');
  const parts = sheetParts();
  list.hidden = !parts;
  piece('loghead').hidden = !parts;
  if (!parts) return;
  if (history.data) {
    parts.renderLog(list, history.data.items ?? [], sheet.keys ?? [], sheet.cancel_keys ?? []);
    return;
  }
  list.textContent = '';
  list.append(el('li', '', history.status === 0 ? OFFLINE : '기록을 못 불러왔어요. 다시 눌러 주세요.'));
}

function fromHtml(html: string): DocumentFragment {
  const template = document.createElement('template');
  template.innerHTML = html;
  return template.content;
}

function updateHomeRow(row: Element, cells: string, { status_html: status, late }: PartSheet): void {
  const steps = row.querySelector('.fpc-steps');
  const state = row.querySelector('.fpc-st');
  if (!steps) return;
  // 받은 자재 칸은 주문 전체의 수다. 날짜 줄은 그날 몫만 보이므로 있던 칸을 둔다.
  const material = steps.querySelector('[data-foms-mat-day]');
  steps.replaceWith(fromHtml(cells));
  if (material) row.querySelector('[data-foms-mat]')?.replaceWith(material);
  if (status) state?.replaceWith(fromHtml(status));
  row.classList.toggle('is-late', late === 'late');
  row.classList.toggle('is-tight', late === 'tight');
}

export function updateHomeRows(sheet: PartSheet): void {
  const { cells_html: cells } = sheet;
  if (!cells) return;
  for (const row of Array.from(root.querySelectorAll(`[data-foms-home-dayrow="${sheet.order_id}"]`))) updateHomeRow(row, cells, sheet);
}

/**
 * 시공비와 회계팀 지정 요율을 칸마다 저장한다. 칸을 떠나거나 Enter 를 누르면 보낸다.
 *
 * 한 주문의 요청은 하나씩만 보낸다. 겹쳐 보내면 앞 요청 때문에 판 번호가 어긋나 409 가 나므로,
 * 그동안 들어온 값은 모아 두었다가 앞 요청이 돌려준 새 번호로 이어 보낸다.
 */

import { find } from '../lib/dom';
import { parseRateBp, parseWon } from './format';
import { load } from './load';
import { request, RequestError } from './server';
import { notice, rowOf, type EditField, type Row, type SaveSlot, type Tab } from './state';
import { replaceRow } from './table';
import { STALE_MESSAGE } from './words';

const INSTALL_COST_MAX = 1000000000000; // 서버가 받는 가장 큰 시공비와 같다
const BAD_VALUE: Record<EditField, string> = {
  install_cost: '시공비는 숫자만 적어 주세요.',
  rate_override_bp: '요율은 4 또는 3.5 처럼 % 숫자로 적어 주세요.',
};
const INPUT = '[data-settlement-cm-input]';

type Mark = 'saving' | 'error' | null;

/** 칸에 저장 중 · 실패 표시를 한다. 다시 그린 줄은 표시가 없는 새 칸이다. */
function markCell(tab: Tab, orderId: string, field: EditField, kind: Mark): void {
  const line = find(tab.els.rows, `[data-settlement-cm-row="${orderId}"]`);
  const cell = line && find(line, `[data-settlement-cm-cell="${field}"]`);
  if (!cell) return;
  cell.classList.toggle('s-cm-cell--saving', kind === 'saving');
  cell.classList.toggle('s-cm-cell--error', kind === 'error');
  const input = find(cell, INPUT);
  if (!input) return;
  if (kind === 'error') input.setAttribute('aria-invalid', 'true');
  else input.removeAttribute('aria-invalid');
}

function slotOf(tab: Tab, orderId: string): SaveSlot {
  let slot = tab.queue.get(orderId);
  if (!slot) {
    slot = { pending: false, next: null, sent: {} };
    tab.queue.set(orderId, slot);
  }
  return slot;
}

interface SavedData {
  row?: Row;
  input?: { version: number };
}

function takeSaved(tab: Tab, row: Row | null, data: SavedData): void {
  if (data.row && tab.state.basis === 'completion') {
    replaceRow(tab, data.row);
  } else if (row && data.input) {
    row.input_version = data.input.version; // 줄이 표에서 빠졌어도 다음 요청의 판 번호는 맞춘다
    void load(tab);
  }
}

/** 409 는 낡은 화면에서 모은 값을 버리고 지금 값으로 바꾼다. */
function takeStale(tab: Tab, slot: SaveSlot, error: RequestError): void {
  slot.next = null;
  slot.sent = {};
  const current = (error.body?.data as { current?: Row } | undefined)?.current;
  if (current) replaceRow(tab, current);
  else void load(tab);
  notice(tab, STALE_MESSAGE, true);
}

function takeFailure(tab: Tab, orderId: string, slot: SaveSlot, fields: EditField[], error: Error): void {
  if (error instanceof RequestError && error.status === 409) {
    takeStale(tab, slot, error);
    return;
  }
  for (const field of fields) {
    delete slot.sent[field]; // 같은 값으로 다시 해 볼 수 있게
    markCell(tab, orderId, field, 'error');
  }
  notice(tab, error.message, true);
}

async function run(tab: Tab, orderId: string): Promise<void> {
  const slot = slotOf(tab, orderId);
  if (slot.pending || !slot.next) return;
  const payload: Record<string, number | null> = slot.next;
  const fields = Object.keys(payload) as EditField[];
  const row = rowOf(tab, orderId);
  slot.next = null;
  slot.pending = true;
  payload.version = row ? Number(row.input_version) || 0 : 0;
  try {
    const body = await request<SavedData>('PUT', tab.urls.input + encodeURIComponent(orderId), payload);
    takeSaved(tab, row, body.data || {});
    if (slot.next === null) notice(tab, '', false);
  } catch (error) {
    takeFailure(tab, orderId, slot, fields, error as Error);
  } finally {
    slot.pending = false;
    if (slot.next) void run(tab, orderId);
  }
}

/** 마지막으로 보낸 값. 아직 보낸 적이 없으면 줄의 저장값이다. */
function lastValue(tab: Tab, slot: SaveSlot, orderId: string, field: EditField): number | null | undefined {
  if (Object.prototype.hasOwnProperty.call(slot.sent, field)) return slot.sent[field];
  return rowOf(tab, orderId)?.[field] ?? null;
}

/** 칸 값 하나를 저장 줄에 넣는다. 바뀐 것이 없으면 보내지 않는다. */
function commit(tab: Tab, input: HTMLInputElement): void {
  const line = input.closest('[data-settlement-cm-row]');
  if (!line) return;
  const orderId = line.getAttribute('data-settlement-cm-row') ?? '';
  const field = input.getAttribute('data-settlement-cm-input') as EditField;
  const value = field === 'rate_override_bp' ? parseRateBp(input.value) : parseWon(input.value);
  if (typeof value === 'number' && (Number.isNaN(value) || value > INSTALL_COST_MAX)) {
    markCell(tab, orderId, field, 'error');
    notice(tab, BAD_VALUE[field], true);
    return;
  }
  const slot = slotOf(tab, orderId);
  if (value === lastValue(tab, slot, orderId, field)) {
    markCell(tab, orderId, field, null);
    return;
  }
  slot.sent[field] = value;
  slot.next = slot.next || {};
  slot.next[field] = value;
  markCell(tab, orderId, field, 'saving');
  void run(tab, orderId);
}

/** 다음 줄의 같은 칸으로 간다. 없으면 그대로 둔다. */
function focusNext(tab: Tab, input: HTMLInputElement): void {
  const field = input.getAttribute('data-settlement-cm-input');
  const all = Array.from(tab.els.rows.querySelectorAll<HTMLInputElement>(`[data-settlement-cm-input="${field}"]`));
  const next = all[all.indexOf(input) + 1];
  if (next) {
    next.focus();
    next.select();
  }
}

function inputAt(tab: Tab, event: Event): HTMLInputElement | null {
  const target = event.target as Partial<Element>;
  const input = target.closest?.call(event.target as Element, INPUT) as HTMLInputElement | null | undefined;
  return input && tab.root.contains(input) ? input : null;
}

/** 뿌리에서 한 번씩만 듣는다. 줄을 다시 그려도 듣는 곳이 늘지 않는다. */
export function bindRowSave(tab: Tab): void {
  tab.root.addEventListener('change', (event) => {
    const input = inputAt(tab, event);
    if (input) commit(tab, input);
  });
  tab.root.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.isComposing) return;
    const input = inputAt(tab, event);
    if (!input) return;
    event.preventDefault();
    commit(tab, input);
    focusNext(tab, input);
  });
}

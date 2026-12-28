/** 표 전체 · 합계 줄 · 비슷한 이름 알림을 그리고, 저장 뒤에는 줄 하나만 바꿔 그린다. */

import { find, make, refill } from '../lib/dom';
import { won } from './format';
import { orderLink, rowElement, sameAsSaved, td } from './row';
import type { EditField, NearMiss, Row, Tab } from './state';
import { STATE_LABELS } from './words';

const WAITING = ['WAIT_COST', 'WAIT_RATE', 'FORECAST'];

/** 화면이 가진 줄로 합계를 다시 센다. 서버 요약과 같이 확정된 줄만 더한다. */
function summarize(rows: readonly Row[]): { total: number; waits: string[] } {
  let total = 0;
  for (const row of rows) if (row.state === 'DONE') total += Number(row.commission) || 0;
  const waits = WAITING.flatMap((key) => {
    const count = rows.filter((row) => row.state === key).length;
    return count > 0 ? [`${STATE_LABELS[key]} ${count}건`] : [];
  });
  return { total, waits };
}

export function renderTotal(tab: Tab): void {
  const host = tab.els.total;
  host.textContent = '';
  const sum = summarize(tab.state.rows);
  const label = td('', '합계');
  // 도면 판이 열리면 거래구분 · 시공비 · 차감 칸이 접히므로 합계 칸도 그만큼 줄인다.
  label.colSpan = (tab.state.basis === 'completion' ? 8 : 9) - (tab.state.peekId ? 3 : 0);
  if (sum.waits.length) label.append(make('span', 's-cm-total-wait', sum.waits.join(' · ')));
  host.append(make('tr', '', [label, td('s-ops-num', won(sum.total)), td('')]));
  tab.parts.peek.sync();
}

export function renderNear(tab: Tab, nearMisses: readonly NearMiss[] | undefined): void {
  const list = nearMisses || [];
  tab.els.near.hidden = !list.length;
  if (!list.length) return;
  tab.els.nearText.textContent = `담당자 이름이 프리랜서와 비슷하지만 다른 주문이 ${list.length}건 있어요`;
  refill(tab.els.nearList, list.map((item) =>
    make('li', '', [orderLink(item.order_id, item.customer_name), ` — 적힌 이름 ${item.name_seen || ''}`])));
}

/** 조회 직후에 표 전체를 다시 그린다. */
export function renderRows(tab: Tab): void {
  const body = tab.els.rows;
  body.textContent = '';
  for (const row of tab.state.rows) body.append(rowElement(tab, row));
  renderTotal(tab);
}

interface Cursor {
  field: EditField;
  value: string;
  dirty: boolean;
}

function cursorIn(line: Element): Cursor | null {
  const active = document.activeElement as HTMLInputElement | null;
  if (!active || !line.contains(active) || !active.hasAttribute('data-settlement-cm-input')) return null;
  const field = active.getAttribute('data-settlement-cm-input') as EditField;
  return { field, value: active.value, dirty: active.value !== active.defaultValue };
}

function restoreCursor(line: Element, row: Row, keep: Cursor): void {
  const input = find<HTMLInputElement>(line, `[data-settlement-cm-input="${keep.field}"]`);
  if (!input) return;
  if (keep.dirty && !sameAsSaved(row, keep.field, keep.value)) input.value = keep.value;
  input.focus();
}

/** 저장 응답의 줄에는 도면 목록이 없어 앞의 것을 이어 받는다. */
function keepRow(rows: Row[], row: Row): void {
  const at = rows.findIndex((each) => String(each.order_id) === String(row.order_id));
  if (at < 0) return;
  if (!row.drawings) row.drawings = rows[at]?.drawings;
  rows[at] = row;
}

/**
 * 줄 하나만 바꿔 그린다. 그 줄에 커서가 있으면 같은 칸으로 되돌리고, 아직 저장 안 된 글자는 지우지 않는다.
 * 빨리 치는 사람의 입력이 다시 그리기에 먹히지 않게 하려는 것이다.
 */
export function replaceRow(tab: Tab, row: Row): void {
  keepRow(tab.state.rows, row);
  const old = find(tab.els.rows, `[data-settlement-cm-row="${String(row.order_id)}"]`);
  if (old) {
    const keep = cursorIn(old);
    const fresh = rowElement(tab, row);
    old.parentNode?.replaceChild(fresh, old);
    if (keep) restoreCursor(fresh, row, keep);
  }
  renderTotal(tab);
}

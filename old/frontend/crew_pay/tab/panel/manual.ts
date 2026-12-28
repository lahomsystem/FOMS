/** 내역 창의 날짜 표에 회계팀이 직접 넣은 줄과 입력 줄을 보인다. 합계는 서버가 더해서 준다. */

import { add, chip, make, orderLink } from '../dom';
import { canWrite } from '../state';
import type { Tab } from '../state';
import type { ManualLine } from '../line-types';
import type { Person } from '../types';
import { unitsExact, won } from '../words';
import { editedNote } from './edited';
import { askDrop } from './manual-dialog';
import { draftOf, draftsOf } from './manual-draft';
import { formRows } from './manual-form';
import { dateCell, detailRows, placeRow, smallText, textButton } from './small-table';

const numberCell = (text: string, className = ''): HTMLTableCellElement => make('td', `s-ipp-num${className}`, text);

function startEditing(tab: Tab, person: Person, day: string, line: ManualLine): void {
  draftsOf(tab, person).editing = draftOf(day, line);
  tab.parts.detail.draw();
  tab.boxes.panel.querySelector<HTMLElement>('.s-ipm-form:not(.is-new) [data-ipm="work"]')?.focus();
}

function rowButtons(tab: Tab, person: Person, day: string, line: ManualLine): HTMLElement | null {
  const id = line.id ?? null;
  if (!canWrite(tab, day) || id === null) return null;
  return add(make('div', 's-ipm-btns'),
    textButton('s-ipa-btn s-ipa-btn--sm', '고치기', () => startEditing(tab, person, day, line)),
    textButton('s-ipa-btn s-ipa-btn--sm', '지우기', () => askDrop(tab, person, day, { ...line, id })));
}

function orderCell({ order_id: orderId, customer_name: customer, address }: ManualLine): HTMLTableCellElement {
  return add(make('td'), orderId && orderLink(orderId, 's-ipp-oid') || null, smallText(customer || '—'), smallText(address || '—'));
}

function itemCell(line: ManualLine): HTMLTableCellElement {
  return add(make('td'), make('div', '', line.item_name || '(이름 없음)'),
    add(make('div', 's-ipp-chiprow'), chip('직접 넣은 줄', 'manual')),
    editedNote([{ record: line.record, what: '넣음' }]));
}

function savedRow(tab: Tab, person: Person, day: string, line: ManualLine): HTMLTableRowElement {
  const units = Number(line.units) || 0;
  return add(make('tr', 's-ipm-row'), dateCell(day), orderCell(line), itemCell(line),
    numberCell(units ? `${unitsExact(units)}자` : '—'), numberCell(won(line.work)),
    add(make('td'), rowButtons(tab, person, day, line)),
    numberCell(Number(line.freight) ? won(line.freight) : '—'), numberCell(won(line.total), ' s-ipp-tot'));
}

/** 가불 줄을 끼운 뒤, 회계 확인 칸을 붙이기 전에 부른다. 마감한 달에는 넣은 줄만 보인다. */
export function drawManualLines(tab: Tab, person: Person, body: HTMLElement): void {
  const isOpen = canWrite(tab);
  const drafts = draftsOf(tab, person);
  const lines = (person.days ?? []).flatMap(({ day, manuals }) => (manuals ?? []).map((line) => ({ day, line })));
  if (!lines.length && !isOpen) return;
  const table = detailRows(body);
  const cancel = (): void => {
    drafts.editing = null;
    tab.parts.detail.draw();
  };
  let isEditing = false;
  for (const { day, line } of lines) {
    const editing = isOpen && canWrite(tab, day) && drafts.editing?.id === line.id ? drafts.editing : null;
    if (editing) isEditing = true;
    const rows = editing ? formRows(tab, person, editing, cancel) : [savedRow(tab, person, day, line)];
    for (const row of rows) placeRow(table, row, day);
  }
  // 고치던 줄을 다른 사람이 지웠다.
  if (!isEditing && !drafts.editing?.busy) drafts.editing = null;
  if (isOpen) table.append(...formRows(tab, person, drafts.adding));
}

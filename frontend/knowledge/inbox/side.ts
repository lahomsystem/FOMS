/**
 * 자세히 보기 안의 옆 견줌 표 — 항목 · 지금 글 · 바뀔 글.
 * 고칠 수 있는 칸에는 입력이 숨어 있다가 [수정 후 승인]을 누르면 열린다.
 */

import { el } from '../shell/dom';
import { diffRows, editRows, valueText } from '../shell/review-view';
import type { Display, FieldChange, FieldValue } from '../lib/types';
import { textDiff } from './diff';
import { isEmpty, shownFields } from './kit';
import type { InboxChange, InboxCtx } from './types';

interface TextRow {
  before: string;
  after: string;
}

/** 표 한 장을 그리는 동안 줄마다 함께 보는 것. */
interface SideParts {
  body: HTMLTableSectionElement;
  editable: Record<string, FieldChange>;
  withBefore: boolean;
  canEdit: boolean;
  display: Display;
}

function enumInput(row: FieldChange, display: Display): HTMLSelectElement {
  const input = el('select', { cls: 'f-select', attrs: { 'data-ds-edit': row.field } });
  [''].concat(row.choices || []).forEach(function (choice) {
    input.appendChild(el('option', { text: choice ? valueText(row.field, choice, display) : '(없음)',
                                     attrs: { value: choice } }));
  });
  return input;
}

function textInput(row: FieldChange, kind: string): HTMLInputElement | HTMLTextAreaElement {
  const types: Record<string, string> = { date: 'date', int: 'number', number: 'number' };
  const type = types[kind] || (row.field === 'text' ? null : 'text');
  return el(row.field === 'text' ? 'textarea' : 'input', { cls: 'f-input', attrs: {
    'data-ds-edit': row.field, rows: row.field === 'text' ? 4 : null, type: type, step: kind === 'number' ? 'any' : null } });
}

/** 고칠 칸 하나 — 자료형에 맞는 입력(글 · 날짜 · 수 · 고르기 · 쉼표 목록). 고르기 글은 이름표(값은 그대로). */
function editInput(row: FieldChange, display: Display): HTMLSelectElement | HTMLInputElement | HTMLTextAreaElement {
  const kind = row.datatype || 'text';
  const input = kind === 'enum' ? enumInput(row, display) : textInput(row, kind);
  const after: FieldValue = row.after;
  input.value = after === null || after === undefined ? '' : (Array.isArray(after) ? after.join(', ') : String(after));
  return input;
}

/** 바뀔 글 칸의 글 — 바뀐 낱말만 색(빠지는 글 빨강 · 들어가는 글 초록, 회색 아님). 글이 아니거나 한쪽이 비면 통째로. */
function afterCell(row: TextRow): HTMLDivElement {
  const cell = el('div', { cls: 'fb-side__view', attrs: { 'data-ds-side-view': '1' } });
  if (!isEmpty(row.before) && row.before !== row.after) {
    textDiff(row.before, row.after).forEach(function (part) {
      if (part.kind === 'del') return;  // 빠지는 글은 왼쪽 칸에 있다
      cell.appendChild(el(part.kind === 'add' ? 'ins' : 'span',
                          { cls: part.kind === 'add' ? 'fb-change__add' : undefined, text: part.text }));
    });
  } else {
    cell.appendChild(el('span', { cls: row.before === row.after ? undefined : 'fb-change__add', text: row.after }));
  }
  return cell;
}

function beforeCell(row: TextRow): HTMLDivElement {
  const cell = el('div');
  if (!isEmpty(row.before) && !isEmpty(row.after) && row.before !== row.after) {
    textDiff(row.before, row.after).forEach(function (part) {
      if (part.kind === 'add') return;
      cell.appendChild(el(part.kind === 'del' ? 'del' : 'span',
                          { cls: part.kind === 'del' ? 'fb-change__del' : undefined, text: part.text }));
    });
  } else {
    cell.appendChild(el('span', { text: row.before }));
  }
  return cell;
}

function sideRow(parts: SideParts, field: string, value: TextRow, label: string, hidden: boolean): void {
  const cell = el('td', { cls: 'f-strong fb-diff__after' });
  const shownRow = { before: value.before || '', after: value.after || '' };
  cell.appendChild(afterCell(shownRow));
  const tds: HTMLElement[] = [el('th', { cls: 'f-muted', text: label, attrs: { scope: 'row' } })];
  if (parts.withBefore) tds.push(el('td', { children: [beforeCell(shownRow)] }));
  if (parts.canEdit && parts.editable[field]) {
    const input = editInput(parts.editable[field]!, parts.display);
    input.hidden = true;
    input.setAttribute('aria-label', '수정할 ' + label);
    cell.appendChild(input);
  }
  tds.push(cell);
  const tr = el('tr', { children: tds });
  if (hidden) { tr.hidden = true; tr.setAttribute('data-ds-extra', '1'); }
  parts.body.appendChild(tr);
}

function sideHead(withBefore: boolean): HTMLTableElement {
  const table = el('table', { cls: 'f-table f-table-compact fb-diff fb-side', attrs: { 'data-ds-side': '1' } });
  table.appendChild(el('caption', { cls: 'f-sr', text: '바뀌는 항목' }));
  const titles = withBefore ? ['항목', '지금 글', '바뀔 글'] : ['항목', '새로 생김'];
  table.appendChild(el('thead', { children: [el('tr', { children: titles.map(function (t) { return el('th', { text: t, attrs: { scope: 'col' } }); }) })] }));
  return table;
}

/** 자세히 보기 안 표 — 항목 · 지금 글 · 바뀔 글(지금 글이 모두 비면 '새로 생김' 한 칸). 고칠 수 있는 칸은 바뀔 글 칸에 입력이 숨어
 *  있다가 [수정 후 승인]을 누르면 그 자리에서 열린다. 고치지 않은 내용 칸(edit_extra)도 그때만 줄이 생긴다. */
export function sideTable(prop: InboxChange, c: InboxCtx, canEdit: boolean): HTMLDivElement | null {
  const shown = shownFields(prop);
  const rows = diffRows(shown, c.display);
  const extra = canEdit ? (prop.edit_extra || []).filter(function (r) { return r.editable !== false; }) : [];
  if (!rows.length && !extra.length) return null;
  const withBefore = shown.some(function (row) { return !isEmpty(row.before); });
  const table = sideHead(withBefore);
  const body = el('tbody');
  const editable: Record<string, FieldChange> = {};
  editRows(prop).forEach(function (r) { editable[r.field] = r; });
  const parts: SideParts = { body, editable, withBefore, canEdit, display: c.display };
  rows.forEach(function (r) { sideRow(parts, r.field, r, r.label, false); });
  const shownNames = rows.map(function (r) { return r.field; });
  const extraRows = diffRows(extra, c.display);
  extra.forEach(function (row, i) {
    if (shownNames.indexOf(row.field) >= 0) return;
    const same = extraRows[i]!;
    sideRow(parts, row.field, { before: same.after, after: same.after }, same.label, true);
  });
  table.appendChild(body);
  return el('div', { cls: 'f-section fb-diff-wrap', children: [table] });
}

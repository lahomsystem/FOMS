/**
 * 승인 대기의 표 한 장 — 이름 · 표시 · 계산기 제품 · 옵션 묶음.
 *
 * 표는 등급과 상관없이 한꺼번에 승인하는 묶음(서버 wide_bins)을 PC 로 열 때만 그린다(규칙 잇기는 한 장씩 카드지만,
 * 되돌릴 때를 위해 표 꼴을 남겨 둔다).
 * - 줄은 처음에 체크를 끈 채로 둔다. 쓸 수 없는 줄(한꺼번에 안 됨 · 기준 판 바뀜)은 disabled. 머리 '모두 고르기'는 줄을 따라간다.
 * - 이름 묶음은 새 한글 이름 칸을 고칠 수 있고, 고친 줄은 하나씩 '고쳐서 승인'으로 간다.
 * 카드가 없으면 아무것도 안 그린다.
 */

import { clear, el } from '../shell/dom';
import type { FieldChange, FieldValue } from '../lib/types';
import { watch } from './clock';
import { place } from './group';
import { button, ctx, statusLine } from './kit';
import type { InboxCard, InboxChange } from './types';

export const prefField = 'payload.pref_label';
const ALIASES = 'payload.aliases';
const SHOWN_WORDS = 3;
const KINDS: Record<string, string> = { product_line: '제품', option: '옵션' };

interface Shape {
  caption: string;
  titles: string[];
  row: (card: InboxCard) => HTMLTableRowElement;
  help: string;
}

/** 체크한 줄 — 이름을 안 고친 줄은 한꺼번에(ids), 고친 줄은 하나씩(edits). */
export interface Collected {
  ids: number[];
  edits: { id: number; name: string }[];
}

function rowOf(view: InboxChange, field: string): FieldChange | null {
  const rows = (view && view.fields) || [];
  return rows.find(function (row) { return row.field === field; }) || null;
}

/** 다른 이름 — 앞 세 개만 작은따옴표로, 나머지는 '외 n개'. */
function words(list: FieldValue): string {
  const all: string[] = Array.isArray(list) ? list : [];
  const out = all.slice(0, SHOWN_WORDS).map(function (w) { return "'" + w + "'"; }).join(', ');
  return all.length > SHOWN_WORDS ? out + ' 외 ' + (all.length - SHOWN_WORDS) + '개' : (out || '(없음)');
}

function usable(view: InboxChange): boolean {
  return !!view.bulk_ok && !(view.base && view.base.changed);
}

function check(view: InboxChange, label: string): HTMLTableCellElement {
  const box = el('input', { attrs: { type: 'checkbox', 'data-ds-row-check': view.id, 'aria-label': label + ' 승인 선택' } });
  box.checked = false;  // 고른 줄만 승인 — 쓸 수 있는지는 disabled 로만
  box.disabled = !usable(view);
  return el('td', { children: [el('span', { cls: 'f-check', children: [box] })] });
}

function head(titles: string[], ready: number): HTMLTableSectionElement {
  const all = el('input', { attrs: { type: 'checkbox', 'data-ds-check-all': '1', 'aria-label': '전체 선택' } });
  all.checked = false;
  all.disabled = !ready;
  const line = el('tr', { children: [el('th', { attrs: { scope: 'col' }, children: [el('span', { cls: 'f-check', children: [all] })] })] });
  titles.forEach(function (t) { line.appendChild(el('th', { text: t, attrs: { scope: 'col' } })); });
  return el('thead', { children: [line] });
}

function rowBoxes(table: Element): HTMLInputElement[] {
  return Array.from(table.querySelectorAll<HTMLInputElement>('[data-ds-row-check]')).filter(function (b) { return !b.disabled; });
}

/** 머리 상자가 줄을 따라간다 — 모두 체크면 체크 · 일부면 반쯤 · 없으면 꺼짐. */
function syncAll(table: Element): void {
  const all = table.querySelector<HTMLInputElement>('[data-ds-check-all]')!;
  const boxes = rowBoxes(table);
  const on = boxes.filter(function (b) { return b.checked; }).length;
  all.checked = !!boxes.length && on === boxes.length;
  all.indeterminate = on > 0 && on < boxes.length;
}

function onChange(table: Element, target: HTMLInputElement): void {
  const isHead = target.hasAttribute('data-ds-check-all');
  if (isHead) rowBoxes(table).forEach(function (b) { b.checked = target.checked; });
  if (isHead || target.hasAttribute('data-ds-row-check')) syncAll(table);
}

function tr(view: InboxChange, cells: HTMLElement[]): HTMLTableRowElement {
  return el('tr', { attrs: { 'data-change-id': view.id }, children: cells });
}

function nameRow(card: InboxCard): HTMLTableRowElement {
  const view = card.main;
  const pref = rowOf(view, prefField);
  const aliases = rowOf(view, ALIASES);
  const after = pref && pref.after !== null && pref.after !== undefined ? String(pref.after) : (card.title || '');
  const input = el('input', { cls: 'f-input', attrs: { type: 'text', maxlength: 60, 'data-ds-row-name': view.id,
                                                        'data-ds-row-was': after, 'aria-label': card.name + '의 새 한글 이름' } });
  input.value = after;
  input.disabled = !usable(view);
  return tr(view, [check(view, card.name), el('td', { cls: 'f-muted', text: card.name }), el('td', { children: [input] }),
                   el('td', { text: words(aliases ? aliases.after : []) })]);
}

/** 브랜드 이름은 화면에 실린 이름표에서 찾는다(회사마다 다르다). */
function brandName(code: string | null | undefined): string {
  const names = ctx()?.display.brands;
  return (code && names && names[code]) || code || '';
}

function calcRow(card: InboxCard): HTMLTableRowElement {
  const view = card.main;
  const kind = view.link ? '견적 계산기 금액 연결' : (KINDS[card.type] || card.type || '');
  return tr(view, [check(view, card.title || card.name), el('td', { text: card.title || card.name }), el('td', { text: kind }),
                   el('td', { text: brandName(card.brand) })]);
}

function rulesRow(card: InboxCard): HTMLTableRowElement {
  const link: Partial<NonNullable<InboxChange['link']>> = card.main.link || {};
  const rule = link.from_label || link.from || '';
  return tr(card.main, [check(card.main, rule), el('td', { text: rule }), el('td', { text: link.to_label || link.to || '' })]);
}

function markRow(card: InboxCard): HTMLTableRowElement {
  const link: Partial<NonNullable<InboxChange['link']>> = card.main.link || {};
  return tr(card.main, [check(card.main, card.title || card.name), el('td', { text: card.title || card.name }),
                        el('td', { text: link.to_label || link.to || '' })]);
}

const MARK: Shape = { caption: '같은 내용이 적힌 곳 연결', titles: ['지식', '같은 내용이 적힌 곳'], row: markRow,
  help: '지식을 수정할 때 함께 수정해야 할 곳을 알려 줍니다. 체크한 항목만 승인합니다.' };

const SHAPES: Record<string, Shape> = {
  names: { caption: '다른 이름 등록', titles: ['현재 이름', '새 한글 이름', '다른 이름'], row: nameRow,
           help: '새 한글 이름은 눌러서 수정할 수 있습니다. 다른 이름으로 물어도 이 지식을 찾습니다. 체크한 항목만 승인합니다.' },
  calc: { caption: '견적 계산기 제품과 옵션', titles: ['지식', '종류', '브랜드'], row: calcRow,
          help: '목록을 확인하고 맞으면 전체 선택을 누른 뒤 체크한 항목 승인을 눌러 주세요. 금액은 견적 계산기의 금액이 그대로 쓰입니다.' },
  rules: { caption: '지식 연결', titles: ['규칙', '관련 제품, 옵션, 공정 단계'], row: rulesRow,
           help: '규칙마다 관련 제품과 옵션이 맞는지 확인하고, 맞는 항목만 체크해 승인해 주세요. 안내 내용과 금액은 바뀌지 않습니다.' },
  mark: MARK,
};

function sheet(shape: Shape, cards: InboxCard[], ready: number): HTMLTableElement {
  const table = el('table', { cls: 'f-table f-table-compact fb-rows' });
  table.appendChild(el('caption', { cls: 'f-sr', text: shape.caption }));
  table.appendChild(head(shape.titles, ready));
  const body = el('tbody');
  cards.forEach(function (card) { body.appendChild(shape.row(card)); });
  table.appendChild(body);
  table.addEventListener('change', function (event) { onChange(table, event.target as HTMLInputElement); });
  return table;
}

/** 표 한 장 + 안내 + '체크한 줄 승인' — 카드가 없으면 아무것도 안 그린다. */
export function render(list: Node, cards: InboxCard[] | null | undefined, bin: string,
                       deferred?: Record<string, unknown> | null, later?: Node | null): void {
  clear(list);
  const rest = place(list, later, cards, deferred);  // 묶음 카드는 표 위
  if (!rest.length) return;
  const shape = SHAPES[bin] || MARK;
  const ready = rest.filter(function (card) { return usable(card.main); }).length;
  const table = sheet(shape, rest, ready);
  const li = el('li', { cls: 'f-card f-card-compact f-col fb-icard' });
  watch(li, 'table:' + bin);  // 표가 보인 시간 — 한꺼번에 승인 몫
  li.appendChild(el('div', { cls: 'f-scroll-x', children: [table] }));
  li.appendChild(el('p', { cls: 'f-help', text: shape.help }));
  const apply = button('체크한 항목 승인', null, 'f-btn-primary', 'tick');
  apply.setAttribute('data-ds-table-apply', bin);
  apply.disabled = !ready;
  li.appendChild(el('div', { cls: 'f-actions', children: [apply] }));
  li.appendChild(statusLine('data-ds-table-status'));
  list.appendChild(li);
}

export function collect(list: Element): Collected {
  const out: Collected = { ids: [], edits: [] };
  Array.from(list.querySelectorAll<HTMLInputElement>('[data-ds-row-check]')).forEach(function (box) {
    if (!box.checked || box.disabled) return;
    const id = Number(box.getAttribute('data-ds-row-check'));
    const input = list.querySelector<HTMLInputElement>('[data-ds-row-name="' + id + '"]');
    const name = input ? input.value.trim() : '';
    if (input && name && name !== input.getAttribute('data-ds-row-was')) out.edits.push({ id: id, name: name });
    else out.ids.push(id);
  });
  return out;
}

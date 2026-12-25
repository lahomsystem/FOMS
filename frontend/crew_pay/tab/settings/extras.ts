/** 설정의 추가 항목표: 정산 담당자가 줄마다 넣을 수 있는 항목. */

import { add, make } from '../dom';
import { numberInput, textInput } from '../fields';
import type { ExtraItem } from '../types';
import { actions, button, cell, marked, markedRow, moneyOf, newKey, settingBox, settingTable, valueOf } from './kit';

/** 단위를 비워 두었을 때 쓰는 값. 서버도 같은 값을 넣는다. */
const DEFAULT_UNIT = '건';
const LONGEST_UNIT = 10;

function freeAmountCheck(checked: boolean): HTMLLabelElement {
  const check = make('input');
  check.type = 'checkbox';
  check.checked = checked;
  check.setAttribute('data-ip-free', '1');
  return add(make('label', 's-ip-set-chk'), check, '금액은 그때 적음');
}

function priceCell(label: string, item: Partial<ExtraItem>): HTMLTableCellElement {
  const from = make('span', 's-ip-set-from', ' 부터');
  from.hidden = !item.free_amount;
  from.setAttribute('data-ip-from', '1');
  return cell('num', marked(numberInput(item.unit_price, '원'), 'data-ip-price', `${label} 단가`), from);
}

function unitCell(label: string, unit: string): HTMLTableCellElement {
  const box = marked(textInput(unit, DEFAULT_UNIT), 'data-ip-unit', `${label} 단위`);
  box.maxLength = LONGEST_UNIT;
  box.classList.add('s-ip-set-in--unit');
  return cell('s-ip-set-unit', box, '당');
}

function fillRow(row: HTMLTableRowElement, name: HTMLElement, label: string, item: Partial<ExtraItem>, unit: string): HTMLTableRowElement {
  const tools = cell('s-ip-set-tools', freeAmountCheck(!!item.free_amount), button('지우기', 'data-ip-del', { tone: 'sm', edits: true }));
  return add(row, cell('', name), priceCell(label, item), unitCell(label, unit), tools);
}

function extraRow(item: ExtraItem): HTMLTableRowElement {
  const row = markedRow('data-ip-extra-row');
  row.setAttribute('data-ip-key', item.key || newKey());
  row.setAttribute('data-ip-label-name', item.label || '');
  return fillRow(row, make('b', '', item.label), item.label || '새 항목', item, item.unit || DEFAULT_UNIT);
}

export function newExtraRow(): HTMLTableRowElement {
  const row = markedRow('data-ip-extra-row');
  row.setAttribute('data-ip-key', newKey());
  return fillRow(row, marked(textInput('', '항목 이름'), 'data-ip-label', '새 항목 이름'), '새 항목', {}, '');
}

export function extraBox(items: readonly ExtraItem[]): HTMLElement {
  const { table, body } = settingTable(['항목', '#단가(원)', '단위', ''], 'data-ip-extras');
  add(body, ...items.map(extraRow));
  return add(
    settingBox('② 추가 항목표', '정산 담당자가 줄마다 넣을 수 있는 항목입니다.'),
    table,
    actions(button('+ 항목 추가', 'data-ip-add-extra', { edits: true })),
  );
}

/** 단가를 비워 두면 NaN 으로 두어 저장하기 전에 걸린다. 금액을 그때 적는 항목은 비워 두면 0 원이다. */
function collectExtra(row: Element): ExtraItem {
  const label = row.getAttribute('data-ip-label-name') || valueOf(row, 'data-ip-label');
  if (!label) throw new Error('추가 항목 이름을 적어 주세요.');
  const free = !!row.querySelector<HTMLInputElement>('[data-ip-free]')?.checked;
  const price = moneyOf(valueOf(row, 'data-ip-price'), `'${label}' 단가`);
  return {
    key: row.getAttribute('data-ip-key') ?? '',
    label,
    unit_price: price ?? (free ? 0 : NaN),
    unit: valueOf(row, 'data-ip-unit') || DEFAULT_UNIT,
    free_amount: free,
  };
}

export function collectExtras(form: ParentNode): ExtraItem[] {
  return Array.from(form.querySelectorAll('[data-ip-extra-row]'), collectExtra);
}

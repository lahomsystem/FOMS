/** 설정의 AS 항목: AS 방문 줄에서 고를 수 있는 항목과 금액. */

import { add, make } from '../dom';
import { numberInput, textInput } from '../fields';
import type { AsItem, PriceVersion } from '../types';
import { actions, button, cell, marked, markedRow, moneyOf, newKey, settingBox, settingTable, valueOf } from './kit';

/** 하루 최소 자수를 정하지 않았을 때 쓰는 값. */
const DEFAULT_MIN_UNITS = 5;

const notesFor = (minUnits: number): string[] => [
  'AS 방문 줄은 자수가 아니라 이 금액이 그 줄의 시공비가 됩니다.',
  `AS 줄은 ${minUnits}자까지 채우는 자수에 넣지 않습니다.`,
  '이 방문 장소도 그날 가장 먼 곳 운임 계산에 들어갑니다. 운임은 하루에 한 번만 붙습니다.',
  '목록에 없는 금액은 확인 필요의 AS 줄에서 직접 넣을 수 있습니다.',
];

function asRow({ key, label, amount }: Partial<AsItem>): HTMLTableRowElement {
  const row = markedRow('data-ip-as-row');
  row.setAttribute('data-ip-key', key || newKey());
  return add(
    row,
    cell('', marked(textInput(label, '항목 이름'), 'data-ip-label', 'AS 항목 이름')),
    cell('num', marked(numberInput(amount, '원'), 'data-ip-price', `${label || '새 항목'} 금액`)),
    cell('', button('지우기', 'data-ip-as-del', { tone: 'sm', edits: true })),
  );
}

/** 항목이 하나도 없을 때만 안내 줄을 둔다. */
function syncEmptyRow(body: Element): void {
  const empty = body.querySelector('[data-ip-as-empty]');
  if (body.querySelector('[data-ip-as-row]')) {
    empty?.remove();
    return;
  }
  if (empty) return;
  const note = cell('s-ip-set-muted', '항목이 없습니다. [+ 항목 추가]를 눌러 주세요.');
  note.colSpan = 3;
  add(body, add(markedRow('data-ip-as-empty'), note));
}

export function asBox({ as_items: items = [], min_day_units: minUnits }: PriceVersion): HTMLElement {
  const { table, body } = settingTable(['항목 이름', '#금액(원)', ''], 'data-ip-as');
  add(body, ...items.map(asRow));
  syncEmptyRow(body);
  const buttons = actions(button('+ 항목 추가', 'data-ip-add-as', { edits: true }), button('저장', 'data-ip-save', { tone: 'pri' }));
  const notes = notesFor(minUnits || DEFAULT_MIN_UNITS).map((note) => make('li', '', note));
  return add(
    settingBox('⑤ AS 항목', 'AS 방문 줄에서 고를 수 있는 항목과 금액입니다. 부가세 별도.', 's-ip-set-box--wide'),
    add(make('div', 's-ip-set-aswrap'), add(make('div'), table, buttons), add(make('ul', 's-ip-set-notes'), ...notes)),
  );
}

export function addAsRow(form: ParentNode): void {
  const body = form.querySelector('[data-ip-as]');
  if (!body) return;
  const row = asRow({});
  body.appendChild(row);
  syncEmptyRow(body);
  row.querySelector<HTMLInputElement>('[data-ip-label]')?.focus();
}

export function removeAsRow(pressed: Element): void {
  const row = pressed.closest('tr');
  const body = row?.closest('tbody');
  row?.remove();
  if (body) syncEmptyRow(body);
}

/** 금액을 비워 두면 NaN 으로 두어 저장하기 전에 걸린다. */
export function collectAsItems(form: ParentNode): AsItem[] {
  return Array.from(form.querySelectorAll('[data-ip-as-row]'), (row) => {
    const label = valueOf(row, 'data-ip-label');
    if (!label) throw new Error('⑤ AS 항목 이름을 적어 주세요.');
    const amount = moneyOf(valueOf(row, 'data-ip-price'), `'${label}' 금액`);
    return { key: row.getAttribute('data-ip-key') ?? '', label, amount: amount ?? NaN };
  });
}

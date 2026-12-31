/** 한 달이나 하루를 볼 때의 표. 한 사람이 한 줄이고, 지급 방식마다 소계를 둔다. */

import { branchSmall } from '../branch/totals';
import { decoratePerson } from '../closing/check-cell';
import { isPaid } from '../closing/paid';
import { add, make, need } from '../dom';
import type { Tab } from '../state';
import type { Person, TaxType, Totals } from '../types';
import { dayMinText, netPay, won } from '../words';
import type { Amount } from '../words';
import { boldCell, emptyRow, extrasCell, groupHead, numberCell, subtotalLabel, taxPill, unitsText } from './cells';
import { groupByTax, moneyOf, numberOr0, showsEveryone, showsSomeDays, sumMoney, taxTypeOf, unitsOf, visiblePeople, worksOnDay } from './people';

const COLUMNS = 10;
const ROW = 'data-settlement-ip-row';
const TAX_BY_MONTH = '세금은 달로 셉니다';

/** 실지급액 아래에 적는 뺀 세금이나 더한 부가세. */
function taxNote(type: TaxType, tax: Amount, vat: Amount): string {
  const cut = numberOr0(tax);
  const added = numberOr0(vat);
  if (type === 'WITHHOLD_3_3') return `공제 ${won(cut)}`;
  return type === 'VAT_10' && added ? `부가세 ${won(added)} 포함` : '';
}

function payCell(pay: Amount, note: string): HTMLTableCellElement {
  return add(boldCell(won(pay)), note ? make('span', 's-ip-sub2', note) : null);
}

/** 이름 옆의 확인 건수. 누르면 확인 필요에서 이 사람의 카드로 간다. */
function checksButton(worker: string, checks: readonly string[]): HTMLButtonElement {
  const button = make('button', 's-ip-chip s-ip-chip--warn s-ip-issuechip', `확인 ${checks.length}건`);
  button.type = 'button';
  button.title = checks.join(' · ');
  button.setAttribute('data-settlement-ip-issues-for', worker);
  return button;
}

function nameCell({ worker, worker_key: key, checks }: Person): HTMLTableCellElement {
  const button = make('button', 's-ip-namebtn', worker);
  button.type = 'button';
  button.setAttribute('data-settlement-ip-open', key);
  button.setAttribute('aria-label', `${worker} 내역 열기`);
  const cell = add(make('td', 's-ip-name'), button);
  return checks?.length ? add(cell, ' ', checksButton(worker, checks)) : cell;
}

function payNote(tab: Tab, type: TaxType, { pay, tax, vat }: ReturnType<typeof moneyOf>): string {
  if (showsSomeDays(tab)) return TAX_BY_MONTH;
  return pay === null ? '' : taxNote(type, tax, vat);
}

function personRow(tab: Tab, person: Person): HTMLTableRowElement {
  const type = taxTypeOf(person.tax_type);
  const money = moneyOf(tab, person);
  const name = nameCell(person);
  const row = add(
    make('tr', 's-ip-person'),
    name,
    add(make('td'), taxPill(type)),
    numberCell(person.days ? `${person.days.length}일` : '—'),
    numberCell(unitsText(unitsOf(tab, person))),
    add(numberCell(won(money.construction)), branchSmall(tab, person)),
    numberCell(won(money.freight)),
    extrasCell(money.extras, money.adjustment),
    boldCell(won(money.total)),
    payCell(money.pay, payNote(tab, type, money)),
  );
  row.setAttribute(ROW, person.worker_key);
  decoratePerson(tab, person, row, name);
  return row;
}

function moneyCells(sum: Totals, note: string): HTMLTableCellElement[] {
  return [
    numberCell(unitsText(sum.units_filled)),
    numberCell(won(sum.construction)),
    numberCell(won(sum.freight)),
    extrasCell(sum.extras, sum.adjustment),
    boldCell(won(sum.total)),
    payCell(netPay(sum), note),
  ];
}

function subtotalRow(tab: Tab, type: TaxType, people: number, sum: Totals): HTMLTableRowElement {
  const label = make('td', '', subtotalLabel(type, people));
  label.colSpan = 3;
  const note = showsSomeDays(tab) ? TAX_BY_MONTH : taxNote(type, sum.tax, sum.vat);
  return add(make('tr', 's-ip-subt'), make('td'), label, ...moneyCells(sum, note));
}

/** 맨 아래 합계에는 세금을 따로 적지 않는다. */
function totalRow(people: number, sum: Totals): HTMLTableRowElement {
  const label = make('td', '', `전체 (${people}명)`);
  label.colSpan = 4;
  return add(make('tr', 's-ip-grand'), label, ...moneyCells(sum, ''));
}

/** 묶음에서 확인 끝이 몇 명인지. 마감한 달은 돈을 드린 사람을 센다. */
function progressOf({ state }: Tab, group: readonly Person[]): string {
  const closed = !!state.data?.closed;
  const done = group.filter((person) => closed ? isPaid(person) : person.checked).length;
  return ` · ${closed ? '돈 드림' : '확인 끝'} ${done}/${group.length}명`;
}

/** 자수 칸의 머리. 날마다 최소 자수가 다르면 숫자를 적지 않는다. */
function unitsHead(people: readonly Person[]): string {
  const minimums = [...new Set(people.flatMap((person) => person.days ?? []).map(dayMinText))];
  return `자수(최소 ${minimums.length > 1 ? '자수' : minimums[0] ?? dayMinText(null)} 포함)`;
}

export function markOpen({ boxes, state }: Tab): void {
  for (const row of boxes.rows.querySelectorAll(`tr[${ROW}]`)) {
    row.classList.toggle('is-open', row.getAttribute(ROW) === state.panelKey);
  }
}

export function drawMonth(tab: Tab): void {
  const { boxes: { grid, rows, foot }, state } = tab;
  const { people = [], summary } = state.data ?? {};
  const everyone = people ?? [];
  const shown = visiblePeople(tab, everyone);
  const whole = showsEveryone(tab) ? summary : undefined;
  need(grid, 'units-head').textContent = unitsHead(everyone);
  rows.textContent = '';
  foot.textContent = '';
  state.order = [];
  if (!shown.length) {
    add(rows, emptyRow(everyone.some((person) => worksOnDay(tab, person)) ? '조건에 맞는 시공자가 없습니다.' : '이 기간에는 시공 내역이 없습니다.', COLUMNS));
    return;
  }
  for (const [type, group] of groupByTax(shown, (person) => person.tax_type)) {
    const sum = whole?.groups?.[type] ?? sumMoney(tab, group);
    state.order.push(...group.map((person) => person.worker_key));
    add(rows, groupHead(type, group.length, COLUMNS, progressOf(tab, group)), ...group.map((person) => personRow(tab, person)),
      subtotalRow(tab, type, group.length, sum));
  }
  add(foot, totalRow(shown.length, whole ?? sumMoney(tab, shown)));
  markOpen(tab);
}

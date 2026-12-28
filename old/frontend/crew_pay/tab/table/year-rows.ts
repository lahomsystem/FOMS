/** 한 해를 볼 때의 표. 사람마다 열두 달의 합계만 보이고, 확인 끝과 마감은 없다. */

import { add, make } from '../dom';
import type { Tab } from '../state';
import type { Year, YearPerson } from '../types';
import { won } from '../words';
import type { Amount } from '../words';
import { boldCell, emptyRow, groupHead, numberCell, subtotalLabel, taxPill, unitsText } from './cells';
import { groupByTax, numberOr0, roundUnits, showsEveryone, visiblePeople } from './people';

/** 시공자 · 지급 방식 · 자수 · 열두 달 · 합계 · 실지급액. */
const COLUMNS = 17;

type YearSum = Pick<YearPerson, 'units_filled' | 'total' | 'net' | 'months'>;

function monthsOf(year: number | string): string[] {
  return Array.from({ length: 12 }, (_, index) => `${year}-${String(index + 1).padStart(2, '0')}`);
}

/** 한 해를 볼 때의 표 머리. 마감한 달에는 표시를 단다. */
export function yearHead(tab: Tab): HTMLTableRowElement {
  const { year, months } = tab.year?.data ?? {};
  const closed = new Set((months ?? []).filter((month) => month.closed).map((month) => month.month));
  const monthCells = monthsOf(year || tab.state.year).map((month, index) =>
    add(make('th', 's-ops-num', `${index + 1}월`), closed.has(month) ? make('span', 's-ip-mclosed', '마감') : null));
  return add(make('tr'), make('th', '', '시공자'), make('th', '', '지급 방식'), make('th', 's-ops-num', '자수(최소 자수 포함)'),
    ...monthCells, make('th', 's-ops-num', '합계'), make('th', 's-ops-num', '실지급액'));
}

function sumCells(sum: YearSum, months: readonly string[]): HTMLTableCellElement[] {
  const monthText = (amount: Amount): string => numberOr0(amount) ? won(amount) : '—';
  return [
    numberCell(unitsText(sum.units_filled)),
    ...months.map((month) => numberCell(monthText(sum.months?.[month]))),
    boldCell(won(sum.total)),
    boldCell(won(sum.net)),
  ];
}

function sumPeople(people: readonly YearPerson[], months: readonly string[]): YearSum {
  const sumOf = (pick: (person: YearPerson) => Amount): number => people.reduce((sum, person) => sum + numberOr0(pick(person)), 0);
  return {
    units_filled: roundUnits(sumOf((person) => person.units_filled)),
    total: sumOf((person) => person.total),
    net: sumOf((person) => person.net),
    months: Object.fromEntries(months.map((month) => [month, sumOf((person) => person.months?.[month])])),
  };
}

/** 서버가 셈한 한 해의 합계. */
function serverSum({ summary, months }: Year): YearSum | null {
  return summary ? { ...summary, months: Object.fromEntries((months ?? []).map(({ month, total }) => [month, total])) } : null;
}

function sumRow(className: string, text: string, sum: YearSum, months: readonly string[]): HTMLTableRowElement {
  const label = make('td', '', text);
  label.colSpan = 2;
  return add(make('tr', className), label, ...sumCells(sum, months));
}

export function drawYear(tab: Tab): void {
  const { boxes: { rows, foot }, state } = tab;
  const data = tab.year?.data ?? {};
  const months = monthsOf(data.year || state.year);
  const everyone = data.people ?? [];
  const shown = visiblePeople(tab, everyone);
  rows.textContent = '';
  foot.textContent = '';
  state.order = [];
  if (!shown.length) {
    add(rows, emptyRow(everyone.length ? '조건에 맞는 시공자가 없습니다.' : '이 해에는 시공 내역이 없습니다.', COLUMNS));
    return;
  }
  for (const [type, group] of groupByTax(shown, (person) => person.pay_type)) {
    add(rows, groupHead(type, group.length, COLUMNS), ...group.map((person) => add(
      make('tr', 's-ip-person s-ip-yrow'),
      add(make('td', 's-ip-name'), make('span', 's-ip-yname', person.name)),
      add(make('td'), taxPill(type)),
      ...sumCells(person, months),
    )), sumRow('s-ip-subt', subtotalLabel(type, group.length), sumPeople(group, months), months));
  }
  const total = (showsEveryone(tab) && serverSum(data)) || sumPeople(shown, months);
  add(foot, sumRow('s-ip-grand', `전체 (${shown.length}명)`, total, months));
}

/** 표에 보일 사람을 고르고 지급 방식으로 묶으며, 한 사람의 금액을 정한다. 금액은 서버가 준 값을 더하기만 한다. */

import type { Tab } from '../state';
import { manualSum } from '../sums';
import type { ClearedLine } from '../line-types';
import type { Day, Person, TaxType, Totals } from '../types';
import { netPay } from '../words';
import type { Amount } from '../words';

const TAX_TYPES: readonly TaxType[] = ['WITHHOLD_3_3', 'VAT_10', 'NONE', 'UNSET'];

/** 달의 사람과 해의 사람을 함께 거르는 데 쓰는 칸. */
interface Listed {
  worker?: string | null;
  /** 한 해 자료에는 이름이 여기에 있다. */
  name?: string | null;
  worker_key?: string;
  checked?: boolean;
  days?: Day[];
  cleared?: ClearedLine[];
}

/** 표 한 줄에 보일 금액. 모르는 금액은 null 이다. */
export interface Money {
  construction: number;
  freight: number;
  extras: number | null;
  adjustment: number;
  total: number;
  pay: number | null;
  tax: number;
  vat: number;
}

/** 숫자로 읽을 수 없는 값은 0 으로 본다. */
export function numberOr0(value: Amount): number {
  const amount = Number(value);
  return isFinite(amount) ? amount : 0;
}

const nameOf = ({ worker, name }: Listed): string => worker ?? (name || '');

/** 자수를 소수 첫째 자리로 맞춘다. */
export const roundUnits = (value: number): number => Math.round(value * 10) / 10;

export function taxTypeOf(type: string | null | undefined): TaxType {
  return TAX_TYPES.find((known) => known === type) ?? 'UNSET';
}

/** 그 사람이 간 고객 가운데 이름에 찾는 글이 든 고객이 있다. */
function hasCustomer({ days = [] }: Listed, query: string): boolean {
  return days.some(({ lines, as_lines: asLines, manuals }) =>
    [...lines ?? [], ...asLines ?? [], ...manuals ?? []].some((line) => String(line.customer_name || '').includes(query)));
}

/** 일 보기에서는 그날 시공한 사람만 표에 둔다. 그날 품목을 모두 뺀 사람은 되돌릴 수 있게 남긴다. */
export function worksOnDay({ state: { mode, day } }: Tab, { days = [], cleared = [] }: Listed): boolean {
  return mode !== 'day' || days.length > 0 || cleared.some((line) => line.day === day);
}

/** 시공자 고르기만 거친 사람. 숫자 칸도 쓴다. */
export function pickedPeople<T extends Listed>({ state: { picked } }: Tab, people: readonly T[]): T[] {
  return people.filter((person) => !picked || picked.includes(nameOf(person)));
}

/** 표에 보일 사람. 확인 안 한 사람만 볼 때도 내역 창에 열려 있는 사람은 남긴다. */
export function visiblePeople<T extends Listed>(tab: Tab, people: readonly T[]): T[] {
  const { mode, view, query, data, panelKey } = tab.state;
  const text = query.trim();
  const isDone = (person: T): boolean => !!data?.closed || !!person.checked;
  const onlyUnchecked = mode !== 'year' && view === 'unchecked';
  return pickedPeople(tab, people).filter((person) => {
    if (!worksOnDay(tab, person)) return false;
    if (text && !nameOf(person).includes(text) && !hasCustomer(person, text)) return false;
    return !(onlyUnchecked && isDone(person) && person.worker_key !== panelKey);
  });
}

/** 지급 방식으로 묶는다. 묶음 안은 가나다순으로 두어 금액이 바뀌어도 자리가 움직이지 않는다. */
export function groupByTax<T extends Listed>(people: readonly T[], typeOf: (person: T) => string | null | undefined): [TaxType, T[]][] {
  return TAX_TYPES
    .map((type): [TaxType, T[]] => [type, people.filter((person) => taxTypeOf(typeOf(person)) === type)])
    .filter(([, group]) => group.length)
    .map(([type, group]) => [type, group.sort((a, b) => nameOf(a).localeCompare(nameOf(b), 'ko'))]);
}

/** 날짜나 시공 끝으로 거른 화면. 사람마다 일부 날만 보인다. */
export function showsSomeDays({ state }: Tab): boolean {
  return state.mode === 'day' || state.status !== 'all';
}

/** 아무도 거르지 않아 서버가 셈한 합계를 그대로 쓸 수 있다. */
export function showsEveryone(tab: Tab): boolean {
  const { picked, query, mode, view } = tab.state;
  if (picked || query.trim()) return false;
  return mode === 'year' || (view !== 'unchecked' && !showsSomeDays(tab));
}

/** 5자 채움까지 든 자수. 일부 날만 보이면 보이는 날만 더한다. */
export function unitsOf(tab: Tab, { days = [], units_filled: whole }: Person): number {
  if (!showsSomeDays(tab) && whole !== null && whole !== undefined) return numberOr0(whole);
  return roundUnits(days.reduce((sum, day) => sum + numberOr0(day.units_filled ?? day.units), 0));
}

function wholeMoney(person: Person): Money {
  const { construction, freight, extras, adjustment, total, tax } = person;
  const pay = netPay(person);
  return {
    construction: numberOr0(construction),
    freight: numberOr0(freight),
    extras: extras === null || extras === undefined ? null : numberOr0(extras),
    adjustment: numberOr0(adjustment),
    total: numberOr0(total),
    pay: pay === null || pay === undefined ? null : numberOr0(pay),
    tax: numberOr0(tax?.tax_income) + numberOr0(tax?.tax_local),
    vat: numberOr0(tax?.vat),
  };
}

/** 한 사람의 금액. 일부 날만 보이면 그날들만 더하고, 세금은 달로 세므로 비워 둔다. */
export function moneyOf(tab: Tab, person: Person): Money {
  if (!showsSomeDays(tab)) return wholeMoney(person);
  const sum = { construction: 0, freight: 0, extras: 0, adjustment: 0, total: 0, pay: null, tax: 0, vat: 0 };
  for (const day of person.days ?? []) {
    const freight = numberOr0(day.freight) + manualSum(day, 'freight');
    const extras = numberOr0(day.extras_total);
    const total = numberOr0(day.total);
    sum.freight += freight;
    sum.extras += extras;
    sum.total += total;
    // 그날 합계에서 운임과 추가를 뺀 나머지가 시공비와 5자 채움이다.
    sum.construction += total - freight - extras;
  }
  return sum;
}

/** 여러 사람의 금액을 더한다. */
export function sumMoney(tab: Tab, people: readonly Person[]): Totals {
  const sum = { units_filled: 0, construction: 0, freight: 0, extras: 0, adjustment: 0, total: 0, pay: 0, tax: 0, vat: 0 };
  for (const person of people) {
    const money = moneyOf(tab, person);
    sum.units_filled += unitsOf(tab, person);
    for (const key of ['construction', 'freight', 'extras', 'adjustment', 'total', 'pay', 'tax', 'vat'] as const) sum[key] += money[key] ?? 0;
  }
  return { ...sum, units_filled: roundUnits(sum.units_filled), pay: showsSomeDays(tab) ? null : sum.pay };
}

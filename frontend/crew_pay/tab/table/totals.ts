/** 표 위의 숫자 칸 넷. 지급할 합계 · 시공비 · 운임비 · 확인 필요. */

import { branchKpiText } from '../branch/totals';
import { add, make } from '../dom';
import type { Parts } from '../parts';
import type { Tab } from '../state';
import type { MonthSummary } from '../types';
import { won } from '../words';
import type { Amount } from '../words';
import { moneyOf, numberOr0, pickedPeople, showsSomeDays } from './people';

type Sum = Pick<MonthSummary, 'total' | 'construction' | 'freight' | 'extras' | 'checks'>;

function fill<T extends HTMLElement>(box: T, label: string, value: string, unit: string, note: string): T {
  return add(box, make('div', 's-ip-kpi-k', label),
    add(make('div', 's-ip-kpi-v', value), unit ? make('small', '', unit) : null),
    make('div', 's-ip-kpi-s', note));
}

function moneyBox(label: string, amount: Amount, note: string, className = 's-ip-kpi'): HTMLElement {
  return fill(make('div', className), label, won(amount), '원', note);
}

/** 누르면 확인 필요를 연다. 한 해를 볼 때는 누를 수 없다. */
function checksBox(count: number, isYear: boolean): HTMLButtonElement {
  const button = make('button', 's-ip-kpi s-ip-kpi--alert');
  button.type = 'button';
  button.setAttribute('data-settlement-ip-checks', '1');
  button.disabled = isYear;
  if (isYear) return fill(button, '확인 필요', '—', '', '연 보기에서는 확인하지 않습니다');
  return fill(button, '확인 필요', won(count), '건', count ? '고치기 전에는 합계에 넣지 않습니다 · 눌러서 보기' : '모두 고쳤습니다');
}

function sumOf(people: readonly Pick<Sum, 'total' | 'construction' | 'freight' | 'extras'>[], checks: Amount): Sum {
  const total = (key: 'total' | 'construction' | 'freight' | 'extras'): number =>
    people.reduce((sum, person) => sum + numberOr0(person[key]), 0);
  return { total: total('total'), construction: total('construction'), freight: total('freight'), extras: total('extras'), checks };
}

function monthSum(tab: Tab): Sum {
  const { data, picked } = tab.state;
  const summary = data?.summary;
  if (!picked && summary && !showsSomeDays(tab)) return summary;
  const people = pickedPeople(tab, data?.people ?? []);
  // 사람을 고르지 않았으면 일부 날만 보더라도 달 전체의 확인 건수를 보인다.
  const checks = !picked && summary ? summary.checks : people.reduce((sum, person) => sum + (person.checks ?? []).length, 0);
  return sumOf(people.map((person) => moneyOf(tab, person)), checks);
}

function yearSum(tab: Tab): Sum {
  const { people, summary } = tab.year?.data ?? {};
  if (!tab.state.picked && summary) return summary;
  return sumOf(pickedPeople(tab, people ?? []), 0);
}

/** 시공비 칸의 설명. 한 달을 통째로 볼 때는 지사의 실측비와 운영비용도 알린다. */
function constructionNote(tab: Tab, extras: Amount): string {
  const { mode, data } = tab.state;
  const branch = mode !== 'year' && !showsSomeDays(tab) ? branchKpiText(pickedPeople(tab, data?.people ?? [])) : '';
  return `${branch ? `${branch} · ` : ''}추가 ${won(numberOr0(extras))}원은 따로 셉니다`;
}

function draw(tab: Tab): void {
  const { boxes, state } = tab;
  const isYear = state.mode === 'year';
  const sum = isYear ? yearSum(tab) : monthSum(tab);
  boxes.totals.textContent = '';
  add(boxes.totals,
    moneyBox('지급할 합계', sum.total, `부가세 별도 · 시공비 + 운임 + 추가${state.picked ? ' · 고른 시공자' : ''}`, 's-ip-kpi s-ip-kpi--main'),
    moneyBox('시공비', sum.construction, constructionNote(tab, sum.extras)),
    moneyBox('운임비', sum.freight, '기사님 하루 한 번'),
    checksBox(numberOr0(sum.checks), isYear));
}

export function totalsPart(tab: Tab): Parts['totals'] {
  return { draw: () => draw(tab) };
}

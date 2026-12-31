/** 지사 카드의 왼쪽 칸: 거점 주소, 실측비 요금 네 칸, 적용 시작 달, 다른 달 기준. */

import type { MeasureRule, MeasureSetting } from '../../branch/types';
import { add, make } from '../../dom';
import { monthInput, numberInput, textInput } from '../../fields';
import { readWon, won } from '../../words';
import { button, cell, marked } from '../kit';
import { monthText } from './common';
import type { BranchCard } from './common';

export const RULE_FIELDS: readonly (readonly [keyof MeasureRule, string, string])[] = [
  ['free_km', '이 거리 미만은 기본 금액만', 'km'], ['base', '기본 금액', '원'],
  ['step_km', '그다음 몇 km마다 더할지', 'km'], ['step_pay', '한 번에 더하는 금액', '원'],
];

/** 칸에 적은 요금. 빈칸은 null, 숫자가 아니면 NaN 이다. */
export type TypedRule = Record<keyof MeasureRule, number | null>;

export function readRule(card: ParentNode): TypedRule {
  const typed = (key: string): number | null => readWon(card.querySelector<HTMLInputElement>(`[data-ipb-rule="${key}"]`)?.value ?? '');
  return { free_km: typed('free_km'), base: typed('base'), step_km: typed('step_km'), step_pay: typed('step_pay') };
}

/** 네 칸이 모두 숫자라 셈할 수 있다. */
export function isFull(rule: TypedRule): rule is MeasureRule {
  return RULE_FIELDS.every(([key]) => rule[key] !== null && !Number.isNaN(rule[key])) && (rule.step_km ?? 0) >= 1;
}

let addressCount = 0;

/** 거점 주소 칸과, 주소가 비었을 때의 안내. */
function addressPart(address: string): HTMLElement[] {
  const box = marked(textInput(address, '예) ○○시 ○○로 12'), 'data-ipb-addr', '거점 주소');
  addressCount += 1;
  box.id = `foms-settle-ipb-addr-${addressCount}`;
  const label = make('label', '', '거점 주소');
  label.htmlFor = box.id;
  const empty = make('p', 's-ipp-notice s-ipb-need', '거점 주소가 비어 있습니다. 주소를 넣고 저장하면 그때부터 실측비가 자동으로 계산됩니다.');
  empty.hidden = !!address;
  box.addEventListener('input', () => { empty.hidden = !!box.value.trim(); });
  return [add(make('div', 's-ip-set-field'), label, box), empty];
}

function ruleTable(rule: Partial<MeasureRule>): HTMLTableElement {
  const rows = RULE_FIELDS.map(([key, label, unit]) => {
    const box = numberInput(rule[key]);
    box.classList.add('s-ip-set-in');
    box.setAttribute('aria-label', label);
    box.setAttribute('data-ipb-rule', key);
    return add(make('tr'), cell('', label), cell('num', box, ` ${unit}`));
  });
  return add(make('table', 's-ip-set-tbl'), add(make('tbody'), ...rows));
}

/** 지금 고치는 것 말고 다른 달부터 쓰는 기준. 잘못 넣은 달은 지운다. */
function otherRules(card: BranchCard): HTMLElement | null {
  const rest = card.rules.filter((rule) => rule !== card.latest);
  if (!rest.length) return null;
  const list = make('ul', 's-ip-set-notes');
  const box = add(make('details', 's-ip-region'), make('summary', '', '다른 달 기준'), list);
  const drop = (item: HTMLElement, dropped: MeasureSetting): void => {
    card.rules = card.rules.filter((rule) => rule !== dropped);
    item.remove();
    if (!list.children.length) box.remove();
  };
  add(list, ...rest.map((rule) => {
    const item = make('li');
    const remove = button('지우기', '', { tone: 'sm', edits: true });
    remove.setAttribute('aria-label', `${monthText(rule.from)}부터 쓰는 기준 지우기`);
    remove.addEventListener('click', () => drop(item, rule));
    return add(item, `${monthText(rule.from)}부터: ${rule.origin?.address || '거점 주소 없음'} · `
      + `${rule.free_km}km 미만 ${won(rule.base)}원 · ${rule.step_km}km마다 ${won(rule.step_pay)}원 `, remove);
  }));
  return box;
}

function fromLabel(month: string): HTMLLabelElement {
  const box = monthInput(month);
  box.classList.add('s-ip-set-in', 's-ipb-month');
  box.setAttribute('aria-label', '요금 적용 시작 달');
  box.setAttribute('data-ipb-from', '1');
  return add(make('label', 's-ipb-from'), make('b', '', '적용 시작 달 '), box);
}

export function measurePart(card: BranchCard, month: string): HTMLDivElement {
  const { latest } = card;
  const help = make('p', 's-ip-set-help');
  help.setAttribute('data-ipb-help', '1');
  return add(
    make('div', 's-ipb-col'),
    make('h4', '', '거점과 실측비 요금'),
    ...addressPart(latest?.origin?.address ?? ''),
    make('p', 's-ip-set-help', '거점에서 손님 집까지 자동차로 가는 거리(편도)를 셉니다. 실측한 날마다 집 한 곳에 한 번씩 드리고, 하루에 여러 집을 가도 집마다 드립니다.'),
    ruleTable(latest ?? {}),
    help,
    fromLabel(latest?.from || month),
    make('p', 's-ip-set-help', '달을 그대로 두면 지금 기준을 고치고, 다른 달로 바꾸면 그 달부터 쓰는 기준이 따로 생깁니다. 마감한 달은 바뀌지 않습니다.'),
    otherRules(card),
  );
}

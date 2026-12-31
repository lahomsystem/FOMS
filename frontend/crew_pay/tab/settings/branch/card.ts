/** 지사 한 곳의 카드. */

import type { BranchSetting, MeasureSetting } from '../../branch/types';
import { add, make } from '../../dom';
import type { Tab } from '../../state';
import { button } from '../kit';
import { byFrom, cardsOf, thisMonth } from './common';
import type { BranchCard } from './common';
import { feePart, paintFees } from './fees';
import { measurePart } from './measure';
import { calcPart, preview } from './preview';

/** 적다가 멈추면 금액을 묻는다. */
const WAIT_MS = 300;

/** 지난 것을 고쳐도 받은 설정은 그대로 남게 베껴 쓴다. */
function copyOf<T>(list: T[] | undefined): T[] {
  return JSON.parse(JSON.stringify(list ?? [])) as T[];
}

/** 그 달에 쓰는 기준. 없으면 가장 먼저 시작하는 것이다. */
function ruleOf(rules: readonly MeasureSetting[], month: string): MeasureSetting | null {
  return rules.find((rule) => rule.from <= month) ?? rules[rules.length - 1] ?? null;
}

function cardState(name: string, branch: BranchSetting, month: string): BranchCard {
  const section = make('section', 's-ipb-card');
  section.setAttribute('data-ip-branch', name);
  const rules = copyOf(branch.measure).sort(byFrom);
  const card = { name, section, rules, latest: ruleOf(rules, month), fees: copyOf(branch.monthly_fee), asked: 0 };
  cardsOf.set(section, card);
  return card;
}

/** 요금 칸이나 계산해 볼 거리를 고치면 예를 다시 보인다. */
function previewOnInput(card: BranchCard): void {
  let timer = 0;
  card.section.addEventListener('input', (event) => {
    if (!(event.target as Element).closest('[data-ipb-rule], [data-ipb-km]')) return;
    window.clearTimeout(timer);
    timer = window.setTimeout(() => { void preview(card); }, WAIT_MS);
  });
}

/** `dropped` 는 지사에서 뺀 뒤에 할 일이다. */
export function branchCard(tab: Tab, name: string, branch: BranchSetting, dropped: () => void): HTMLElement {
  // 새로 정하는 달은 이번 달부터다. 처음 보이는 달은 지난달이라 그대로 쓰면 끝난 달에 돈이 붙는다.
  const month = thisMonth();
  const card = cardState(name, branch, tab.state.month || month);
  const drop = button('지사에서 빼기', '', { tone: 'sm', edits: true });
  drop.addEventListener('click', () => {
    card.section.remove();
    dropped();
  });
  add(card.section, add(make('div', 's-ipb-cardhead'), make('h4', '', name), drop),
    add(make('div', 's-ipb-cols'), measurePart(card, month), feePart(tab, card, month, calcPart())));
  paintFees(card);
  previewOnInput(card);
  void preview(card);
  return card.section;
}

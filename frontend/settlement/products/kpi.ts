/** 맨 위 카드 넷. */

import { fill, find, make, withStyle } from '../lib/dom';
import { shareOf } from '../lib/money';
import { count, pctText, rich, won, wonUnit } from './format';
import type { RichPart } from './format';
import type { Frame } from './frame';
import type { Basis, Model } from './model';

interface Card {
  cls: string;
  label: string;
  chip: string;
  head: HTMLElement;
  meter?: number;
  sub: RichPart[];
}

function amountHead(value: string, unit: string): HTMLElement {
  const head = make('div', 's-pr-kpi-value', value);
  if (unit) head.append(make('i', '', unit));
  return head;
}

function nameHead(name: string, share: string): HTMLElement {
  const head = make('div', 's-pr-kpi-value s-pr-kpi-value--name', name);
  if (share) head.append(make('em', '', share));
  head.title = name;
  return head;
}

function topCard(model: Model): Card {
  const basis: Basis = model.total.actual > 0 ? 'actual' : 'expected';
  const [first, second] = model.families.filter((family) => family.isProduct)
    .sort((a, b) => b.sum[basis] - a.sum[basis]);
  const whole = model.total[basis];
  const leader = first && first.sum[basis] > 0 ? first : null;
  const runnerUp = second && second.sum[basis] > 0
    ? ` · 2위 ${second.label} ${pctText(second.sum[basis], whole)}` : '';
  return {
    cls: 's-pr-kpi--top', label: '1위 제품군', chip: basis === 'actual' ? '실제 매출 비중' : '예상 매출 비중',
    head: nameHead(leader?.label ?? '-', leader ? pctText(leader.sum[basis], whole) : ''),
    sub: leader ? [{ b: wonUnit(leader.sum[basis]) }, runnerUp] : ['이 기간에는 매출이 없습니다'],
  };
}

function cardsOf(model: Model): Card[] {
  const { total } = model;
  const rate = shareOf(total.actual, total.expected);
  return [
    { cls: 's-pr-kpi--plan', label: '예상 매출', chip: '시공일 기준', head: amountHead(won(total.expected), '원'),
      sub: ['품목 ', { b: `${count(total.expected_items)}개` }, ` · 할인 전 품목가 ${wonUnit(total.expected_raw)}`] },
    { cls: 's-pr-kpi--real', label: '실제 매출', chip: '시공완료', head: amountHead(won(total.actual), '원'),
      sub: ['품목 ', { b: `${count(total.actual_items)}개` }, ' · 완료 · AS접수 · AS완료'] },
    { cls: 's-pr-kpi--rate', label: '달성률', chip: '실제 ÷ 예상', meter: rate,
      head: amountHead(total.expected ? rate.toFixed(1) : '-', total.expected ? '%' : ''),
      sub: ['남은 예상 ', { b: wonUnit(total.expected - total.actual) }] },
    topCard(model),
  ];
}

function meterBar(percent: number): HTMLElement {
  const fill = withStyle(make('span'), { '--s-pr-pct': `${Math.max(0, Math.min(100, percent))}%` });
  return make('div', 's-pr-meter', [fill]);
}

function cardNode(card: Card): HTMLElement {
  const label = make('div', 's-pr-kpi-label', card.label);
  label.append(make('span', 's-pr-chip-rule', card.chip));
  const node = make('div', `s-pr-kpi ${card.cls}`, [label, card.head]);
  if (card.meter !== undefined) node.append(meterBar(card.meter));
  node.append(rich(make('div', 's-pr-kpi-sub'), card.sub));
  return node;
}

export function renderKpis({ root, model }: Frame): void {
  fill(find(root, '[data-products-kpis]'), ...cardsOf(model).map(cardNode));
}

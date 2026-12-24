/** 제품군별 매출 목록. */

import { find, make, withStyle } from '../lib/dom';
import { count, pctText, rich, wonUnit } from './format';
import type { Frame } from './frame';
import type { Entry, Family, Model, SortKey } from './model';
import type { TipContent } from './tooltip';

const SORT_LABEL: Record<SortKey, string> = { expected: '예상', actual: '실제', orders: '건수' };
const HEAD_TITLES = ['제품군', '예상 · 실제', '실제', '예상', '달성률', '비중', '주문 · 품목(예상)'];

interface Scale { max: number; shareTotal: number; sort: SortKey }

function sortValue(sum: Entry, sort: SortKey): number {
  return sort === 'orders' ? sum.expected_orders : sum[sort];
}

/** 제품 칸과 제품 아닌 칸을 따로, 고른 기준이 큰 것부터 늘어놓는다. */
export function orderedFamilies(model: Model, sort: SortKey): { main: Family[]; rest: Family[] } {
  const ordered = model.families.slice().sort(
    (a, b) => sortValue(b.sum, sort) - sortValue(a.sum, sort) || b.sum.expected - a.sum.expected,
  );
  return {
    main: ordered.filter((family) => family.isProduct),
    rest: ordered.filter((family) => !family.isProduct),
  };
}

const hasSales = (family: Family): boolean => family.sum.expected > 0 || family.sum.actual > 0;

function cell(cls: string, text: string, label = ''): HTMLElement {
  const node = make('div', cls, text);
  if (label) node.setAttribute('data-l', label);
  return node;
}

function rateCell(sum: Entry): HTMLElement {
  const node = cell('s-pr-c-rate', '', '달성률');
  node.append(make('b', '', pctText(sum.actual, sum.expected, 0)));
  return node;
}

function nameCell(family: Family, rank: string, open: boolean): HTMLElement {
  const button = make('button', 's-pr-name', [make('i', 's-pr-rank', rank), make('span', '', family.label)]);
  button.type = 'button';
  button.setAttribute('data-products-fam', family.code);
  button.setAttribute('aria-expanded', String(open));
  button.title = `${family.label} — 대표 품목명 보기`;
  return make('div', 's-pr-c-name', [button]);
}

function barTip({ label, sum }: Family): TipContent {
  return {
    title: label,
    rows: [
      { color: 'var(--s-plan-edge)', label: '예상', value: wonUnit(sum.expected) },
      { color: 'var(--s-accent)', label: '실제', value: wonUnit(sum.actual) },
      { label: '달성률', value: pctText(sum.actual, sum.expected) },
      { label: '할인 전 품목가(예상)', value: wonUnit(sum.expected_raw) },
      { label: '주문 · 품목(예상)', value: `${count(sum.expected_orders)}건 · ${count(sum.expected_items)}개` },
      { label: '주문 · 품목(실제)', value: `${count(sum.actual_orders)}건 · ${count(sum.actual_items)}개` },
    ],
  };
}

function barCell(family: Family, max: number, tip: Frame['tip']): HTMLElement {
  const { label, sum } = family;
  const bar = (cls: string, value: number): HTMLElement =>
    withStyle(make('i', cls), { '--s-pr-w': `${max ? (value / max) * 100 : 0}%` });
  const track = make('div', 's-pr-track', [bar('s-pr-exp', sum.expected), bar('s-pr-act', sum.actual)]);
  track.tabIndex = 0;
  track.setAttribute('aria-label', `${label} 예상 ${wonUnit(sum.expected)}, 실제 ${wonUnit(sum.actual)}`);
  tip.bind(track, () => barTip(family));
  return make('div', 's-pr-c-bar', [track]);
}

/** 제품군 한 줄. rank 가 비어 있으면 순위에 넣지 않는 흐린 줄이다. */
function familyRow(family: Family, rank: string, scale: Scale, frame: Frame): HTMLElement {
  const { sum } = family;
  const open = frame.view.open.has(family.code);
  const orders = cell('s-pr-c-cnt', '', '주문 · 품목');
  rich(orders, [{ b: `${count(sum.expected_orders)}건` }, ` · ${count(sum.expected_items)}개`]);
  const share = pctText(sortValue(sum, scale.sort), scale.shareTotal);
  const state = `${rank ? '' : ' s-pr-row--muted'}${open ? ' s-pr-row--open' : ''}`;
  return make('div', `s-pr-row${state}`, [
    nameCell(family, rank, open),
    barCell(family, scale.max, frame.tip),
    cell('s-pr-c-act', wonUnit(sum.actual)),
    cell('s-pr-c-exp', wonUnit(sum.expected), '예상'),
    rateCell(sum),
    cell('s-pr-c-share', share, `${SORT_LABEL[scale.sort]} 비중`),
    orders,
  ]);
}

function rawLine(label: string, raw: number, shared: number): HTMLElement {
  return rich(make('span'), [
    label, { b: wonUnit(raw) }, ' → 배분 후 ', { b: wonUnit(shared) }, ` (${pctText(shared, raw)})`,
  ]);
}

/** 줄을 눌렀을 때 펼치는 대표 품목명과 할인 전 품목가. */
function detail({ code, sum }: Family, model: Model): HTMLElement {
  const names = model.data.top_names?.[code] ?? [];
  const chips = names.length
    ? names.map((name) => make('span', 's-pr-chip', [String(name[0]), make('i', '', `×${count(name[1])}`)]))
    : [make('span', '', '이 기간에 대표 품목명 자료가 없습니다.')];
  const raw = make('div', 's-pr-raw', [
    rawLine('할인 전 품목가 합(예상) ', sum.expected_raw, sum.expected),
    rawLine('할인 전 품목가 합(실제) ', sum.actual_raw, sum.actual),
  ]);
  return make('div', 's-pr-detail', [
    make('h4', '', '이 제품군으로 묶인 대표 품목명'), make('div', 's-pr-chips', chips), raw,
  ]);
}

function totalRow({ total }: Model): HTMLElement {
  return make('div', 's-pr-row s-pr-row--total', [
    cell('s-pr-c-name', '합계'),
    cell('s-pr-c-bar', ''),
    cell('s-pr-c-act', wonUnit(total.actual)),
    cell('s-pr-c-exp', wonUnit(total.expected), '예상'),
    rateCell(total),
    cell('s-pr-c-share', '100%', '비중'),
    cell('s-pr-c-cnt', `${count(total.expected_items)}개`, '품목'),
  ]);
}

function groupTitle(): HTMLElement {
  const title = make('div', 's-pr-group', '제품 아님 · 분류 밖');
  title.append(make('span', '', '순위·1위에서 뺍니다 — 부대비용과 정리할 데이터'));
  return title;
}

function fillList(host: HTMLElement, frame: Frame): void {
  const { model, view } = frame;
  const { sort } = view.choices;
  const scale: Scale = {
    sort,
    max: Math.max(0, ...model.families.flatMap((family) => [family.sum.expected, family.sum.actual])),
    shareTotal: sort === 'orders' ? model.total.expected_orders : model.total[sort],
  };
  let rank = 0;
  const add = (family: Family, muted: boolean): void => {
    if (!(hasSales(family) || family.sum.expected_orders > 0)) return;
    host.append(familyRow(family, muted ? '' : String(++rank), scale, frame));
    if (view.open.has(family.code)) host.append(detail(family, model));
  };
  const { main, rest } = orderedFamilies(model, sort);
  for (const family of main) add(family, false);
  if (rest.some(hasSales)) {
    host.append(groupTitle());
    for (const family of rest) add(family, true);
  }
}

export function renderFamilies(frame: Frame): void {
  const host = find(frame.root, '[data-products-families]');
  if (!host) return;
  host.replaceChildren();
  if (!frame.model.families.some(hasSales)) {
    host.append(make('div', 's-empty', '이 기간에는 시공일이 잡힌 주문이 없습니다.'));
    return;
  }
  host.append(make('div', 's-pr-row s-pr-row--head', HEAD_TITLES.map((title) => make('span', '', title))));
  fillList(host, frame);
  host.append(totalRow(frame.model));
}

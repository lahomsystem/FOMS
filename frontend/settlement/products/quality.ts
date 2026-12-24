/** 분류를 얼마나 믿을 수 있는지 보여 주는 카드. 기타로 간 몫, 분류 안 된 품목, 검산 줄이다. */

import { find, make, tableHead, withStyle } from '../lib/dom';
import { count, num, pctText, rich, wonUnit } from './format';
import type { RichPart } from './format';
import type { Frame } from './frame';
import type { ProductsData } from './model';

interface Box {
  cls?: string;
  label: string;
  value: string;
  unit: string;
  sub: readonly RichPart[];
}

/** 품목이 가장 많은 건수를 64px 막대로 잡는다. */
const BAR_MAX_PX = 64;

function boxesOf(coverage: NonNullable<ProductsData['coverage']>): Box[] {
  const items = num(coverage.items_total);
  const other = num(coverage.items_other);
  const share = num(coverage.revenue_other_share);
  return [
    {
      cls: 's-pr-dbox--warn', label: '기타로 간 품목', value: count(other), unit: '개',
      sub: [`전체 품목 ${count(items)}개 중 `, { b: pctText(other, items) }],
    },
    { label: '기타 매출 비중', value: (share * 100).toFixed(1), unit: '%', sub: ['배분 후 출고가 기준'] },
    {
      label: '분류된 품목', value: pctText(items - other, items), unit: '',
      sub: ['규칙에 걸린 품목 몫 — 높을수록 이 탭을 믿을 수 있습니다'],
    },
  ];
}

function boxNode(box: Box): HTMLElement {
  const value = make('div', 's-pr-dbox-val', box.value);
  if (box.unit) value.append(make('i', '', box.unit));
  return make('div', `s-pr-dbox${box.cls ? ` ${box.cls}` : ''}`, [
    make('div', 's-pr-dbox-label', box.label), value, rich(make('div', 's-pr-dbox-sub'), box.sub),
  ]);
}

/** 분류 안 된 품목 한 줄. 서버가 준 [품목명, 건수, 품목가 합] 이다. */
function unmappedRow(item: readonly unknown[], most: number): HTMLTableRowElement {
  const [name, times, total] = item;
  const known = item.length > 2;
  const bar = withStyle(make('i', 's-pr-uq-bar'),
    { '--s-pr-w': `${Math.max(2, (num(times) / most) * BAR_MAX_PX)}px` });
  return make('tr', '', [
    make('td', 's-pr-uq-name', String(name)),
    make('td', '', [make('span', 's-pr-uq-cnt', [bar, make('span', '', `${count(times)}건`)])]),
    make('td', '', known ? wonUnit(total) : '-'),
    make('td', '', known && num(times) ? wonUnit(num(total) / num(times)) : '-'),
  ]);
}

function unmappedBody(list: readonly unknown[][]): HTMLTableSectionElement {
  if (!list.length) {
    const cell = make('td', '', '이 기간에 분류 안 된 품목이 없습니다.');
    cell.colSpan = 4;
    return make('tbody', '', [make('tr', '', [cell])]);
  }
  const most = Math.max(...list.map((item) => num(item[1])), 1);
  return make('tbody', '', list.map((item) => unmappedRow(item, most)));
}

/** 검산 줄. 품목가 1원이 매출 얼마로 잡히는지 보여 준다. */
function allocationSpans(check: NonNullable<ProductsData['allocation_check']>): HTMLElement[] {
  const lines: RichPart[][] = [
    ['검산 · 주문 ', { b: `${count(check.orders)}건` }],
    ['출고가 합 ', { b: wonUnit(check.sum_shipping) }],
    ['할인 전 품목가 합 ', { b: wonUnit(check.sum_raw_items) }],
    [
      '배분 비율 ', { b: pctText(num(check.sum_shipping), num(check.sum_raw_items)) },
      ' — 품목가 1원이 매출 이만큼으로 잡힙니다',
    ],
  ];
  return lines.map((parts) => rich(make('span'), parts));
}

export function renderUnmapped({ root, model }: Frame): void {
  const { data } = model;
  find(root, '[data-products-coverage]')?.replaceChildren(...boxesOf(data.coverage ?? {}).map(boxNode));
  const table = find(root, '[data-products-unmapped]');
  if (table) {
    const list = (data.unmapped_top ?? []).filter((item): item is unknown[] => Boolean(item && item.length));
    table.replaceChildren(tableHead(['품목명(원문)', '건수', '품목가 합(할인 전)', '1건 평균']), unmappedBody(list));
  }
  find(root, '[data-products-alloc]')?.replaceChildren(...allocationSpans(data.allocation_check ?? {}));
}

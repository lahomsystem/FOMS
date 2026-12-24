/** 시리즈 표. 시리즈마다 바로 아래에 어느 제품이 몇 개인지 적은 칸을 붙인다. */

import { find, make, tableHead, tableRow } from '../lib/dom';
import { num, pctText, won } from './format';
import { wordOf } from './frame';
import type { Frame } from './frame';
import type { Basis, Family, Model, SeriesGroup } from './model';
import { sumGroups, swatch } from './series-sums';
import type { Sums } from './series-sums';

/** 칸에 적는 짧은 제품 이름. 여기 없는 코드는 서버가 준 이름을 그대로 쓴다. */
const SHORT_NAMES = new Map([
  ['SWING', '여닫이'], ['NOMOLD_SWING', '무몰딩 여닫이'], ['MOLD_SWING', '몰딩 여닫이'], ['SLIDING', '슬라이딩'],
  ['KITCHEN', '부엌가구'], ['REFRIG', '냉장고장'], ['REFRIG_REFORM', '냉장고장 리폼'], ['TV_WALL', 'TV월플렉스'],
  ['HOMECAFE', '홈카페장'], ['SHOE', '신발장'], ['HANGER', '시스템행거'], ['STORAGE', '수납장'], ['DOOR', '도어'],
  ['EXTRA', '부대비용'], ['PLACEHOLDER', '미입력'], ['OTHER', '기타'],
]);

/** 표 한 장을 그리는 데 드는 것. */
interface Sheet {
  model: Model;
  basis: Basis;
  families: readonly Family[];
  actual: Sums;
  expected: Sums;
  /** 비중의 분모. */
  share: number;
}

function quantityOf(sheet: Sheet, code: string, family: Family): number {
  const key = sheet.basis === 'actual' ? 'actual_items' : 'expected_items';
  return num(family.sum.series.get(code)?.[key]);
}

function quantity(sheet: Sheet, codes: readonly string[]): number {
  let total = 0;
  for (const family of sheet.families) for (const code of codes) total += quantityOf(sheet, code, family);
  return total;
}

function figures(sheet: Sheet, actual: number, expected: number, codes: readonly string[]): string[] {
  return [
    won(actual), won(expected), `${quantity(sheet, codes).toLocaleString('ko-KR')}개`,
    pctText(sheet.basis === 'actual' ? actual : expected, sheet.share),
  ];
}

/** 시리즈 하나가 어느 제품에 몇 개 들어갔는지. 하나도 없으면 줄을 내지 않는다. */
function chipRows(sheet: Sheet, code: string): HTMLElement[] {
  const list = sheet.families
    .map((family) => ({ family, items: quantityOf(sheet, code, family) }))
    .filter((chip) => chip.items > 0)
    .sort((a, b) => b.items - a.items);
  if (!list.length) return [];
  const name = sheet.model.seriesLabels.get(code) ?? code;
  const chips = list.map(({ family, items }) => make('span', 's-pr-sechip', [
    `${name} ${SHORT_NAMES.get(family.code) || family.label}`, make('b', '', `${items.toLocaleString('ko-KR')}개`),
  ]));
  const box = make('td', '', chips);
  box.colSpan = 5;
  return [make('tr', 's-pr-dt-chips', [box])];
}

/** '기타 시리즈' 안의 시리즈를 예상 매출이 큰 것부터 한 줄씩. */
function otherRows(sheet: Sheet, codes: readonly string[]): HTMLElement[] {
  const sales = (code: string, basis: Basis): number =>
    sheet.families.reduce((total, family) => total + (family.sum.series.get(code)?.[basis] ?? 0), 0);
  // 화면에 처음 나온 차례를 살려야 매출이 같은 시리즈의 순서가 흔들리지 않는다.
  const seen = new Set(sheet.families.flatMap((family) => Array.from(family.sum.series.keys())));
  return Array.from(seen)
    .filter((code) => codes.includes(code))
    .sort((a, b) => sales(b, 'expected') - sales(a, 'expected'))
    .flatMap((code) => {
      const expected = sales(code, 'expected');
      const actual = sales(code, 'actual');
      if (!(expected > 0) && !(actual > 0) && quantity(sheet, [code]) === 0) return [];
      const row = tableRow([sheet.model.seriesLabels.get(code) ?? code, ...figures(sheet, actual, expected, [code])]);
      row.className = 's-pr-dt-sub';
      return [row, ...chipRows(sheet, code)];
    });
}

function groupRows(sheet: Sheet, group: SeriesGroup): HTMLElement[] {
  const codes = Array.from(sheet.model.seriesLabels.keys()).filter((code) => sheet.model.groupOf(code) === group.key);
  const actual = sheet.actual.get(group.key) ?? 0;
  const expected = sheet.expected.get(group.key) ?? 0;
  const cells = figures(sheet, actual, expected, codes).map((text) => make('td', '', text));
  const row = make('tr', '', [make('td', '', [swatch(group.color), group.label]), ...cells]);
  if (group.key === '__other') return [row, ...otherRows(sheet, codes)];
  // 기본(시리즈 없음)에는 칸을 붙이지 않는다. 제품군 전체 목록이 되어 위 제품군 카드와 겹친다.
  return group.key === 'BASIC' ? [row] : [row, ...chipRows(sheet, group.key)];
}

export function renderSeriesTable({ root, model, view }: Frame, families: readonly Family[]): void {
  const table = find(root, '[data-products-series-table]');
  if (!table) return;
  const basis = view.choices.se;
  const actual = sumGroups(model, families, 'actual');
  const expected = sumGroups(model, families, 'expected');
  const share = Array.from((basis === 'actual' ? actual : expected).values()).reduce((a, b) => a + b, 0);
  const sheet: Sheet = { model, basis, families, actual, expected, share };
  const word = wordOf(basis);
  table.append(tableHead(['시리즈', '실제', '예상', `수량(${word})`, `${word} 비중`]));
  table.append(make('tbody', '', model.seriesGroups.flatMap((group) => groupRows(sheet, group))));
}

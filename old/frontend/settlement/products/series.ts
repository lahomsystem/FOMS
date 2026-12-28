/** 시리즈 카드의 범례와 막대. 아래 표는 series-table.ts 가 그린다. */

import { fill, find, make, setText, withStyle } from '../lib/dom';
import { shareOf } from '../lib/money';
import { won, wonUnit } from './format';
import { wordOf } from './frame';
import type { Frame } from './frame';
import type { Family, SeriesGroup } from './model';
import { addUp, groupSums, sumGroups, swatch } from './series-sums';
import type { Sums } from './series-sums';
import { renderSeriesTable } from './series-table';

function barPiece(group: SeriesGroup, percent: number): HTMLElement {
  const round = `${Math.round(percent)}%`;
  const text = percent >= 22 ? `${group.label} ${round}` : percent >= 9 ? round : '';
  const node = make('div', `s-pr-chseg${group.dark ? ' s-pr-chseg--dark' : ''}`, text);
  return withStyle(node, { '--s-pr-pct': `${percent}%`, '--s-pr-c': group.color });
}

function seriesBar(frame: Frame, sums: Sums, title: string): HTMLElement {
  const basis = frame.view.choices.se;
  const bar = make('div', `s-pr-chbar${basis === 'expected' ? ' s-pr-chbar--plan' : ''}`);
  const whole = addUp(sums);
  if (!(whole > 0)) return bar;
  for (const group of frame.model.seriesGroups) {
    const value = sums.get(group.key) ?? 0;
    if (!(value > 0)) continue;
    const percent = shareOf(value, whole);
    const piece = barPiece(group, percent);
    frame.tip.bind(piece, () => ({
      title: `${title} · ${group.label}`,
      rows: [
        { color: group.color, label: wordOf(basis), value: wonUnit(value) },
        { label: '비중', value: `${percent.toFixed(1)}%` },
      ],
    }));
    bar.append(piece);
  }
  return bar;
}

/** 전체 막대와 제품군마다의 막대를 채운다. 매출이 하나도 없으면 안내 글만 적고 false 를 돌려준다. */
function fillBars(host: HTMLElement, frame: Frame, families: readonly Family[]): boolean {
  const basis = frame.view.choices.se;
  const sums = sumGroups(frame.model, families, basis);
  const total = addUp(sums);
  if (!(total > 0)) {
    host.append(make('div', 's-empty', `이 기간에는 시리즈별 ${wordOf(basis)} 매출이 없습니다.`));
    return false;
  }
  host.append(make('div', 's-pr-chline s-pr-chline--total', [
    make('b', '', '전체'), seriesBar(frame, sums, '전체'), make('span', '', wonUnit(total)),
  ]));
  for (const family of families.slice().sort((a, b) => b.sum[basis] - a.sum[basis])) {
    const own = groupSums(frame.model, family.sum, basis);
    const amount = addUp(own);
    if (!(amount > 0)) continue;
    const name = make('b', '', family.label);
    name.title = family.label;
    host.append(make('div', 's-pr-chline', [name, seriesBar(frame, own, family.label), make('span', '', won(amount))]));
  }
  return true;
}

export function renderSeries(frame: Frame): void {
  const { root, model, view } = frame;
  const list = find(root, '[data-products-series]');
  const table = find(root, '[data-products-series-table]');
  if (!list || !table) return;
  fill(find(root, '[data-products-series-legend]'),
    ...model.seriesGroups.map((group) => make('span', 's-lg', [swatch(group.color), group.label])),
  );
  fill(list);
  fill(table);
  const families = model.families.filter((family) => family.sum.series.size > 0);
  const withSales = families.filter((family) => family.sum[view.choices.se] > 0).length;
  setText(find(root, '[data-products-series-sub]'), `도어 라인별 · 시리즈 정보가 있는 ${withSales}개 제품군`);
  if (fillBars(list, frame, families)) renderSeriesTable(frame, families);
}

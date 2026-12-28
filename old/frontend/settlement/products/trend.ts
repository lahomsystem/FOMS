/** 월별 추이 카드. 매출이 큰 제품군 다섯과 나머지를 작은 차트로 늘어놓는다. */

import { niceAxis } from '../lib/chart';
import { fill, find, make, setText } from '../lib/dom';
import { monthKo, num, rich, won } from './format';
import type { RichPart } from './format';
import type { Frame } from './frame';
import type { Family, Model, TrendMode } from './model';
import { drawMini } from './trend-chart';
import type { Point } from './trend-chart';

const TOP_PANELS = 5;

interface Panel {
  label: string;
  title: string;
  rest: boolean;
  points: Point[];
  max: number;
}

/** 축의 끝값. 그릴 값이 없으면 1 이다. */
const axisTop = (max: number): number => niceAxis(max, 1)?.top ?? 1;

function pointsOf(model: Model, families: readonly Family[]): Point[] {
  return model.months.map((month) => {
    const byFamily = model.data.trend?.by_month?.[month] ?? {};
    let expected = 0;
    let actual = 0;
    for (const { code } of families) {
      expected += num(byFamily[code]?.expected);
      actual += num(byFamily[code]?.actual);
    }
    return { month, expected, actual };
  });
}

function panelOf(model: Model, label: string, families: readonly Family[], mode: TrendMode, rest: boolean): Panel {
  const points = pointsOf(model, families);
  const heights = points.map((point) =>
    mode === 'both' ? Math.max(point.expected, point.actual) : point[mode]);
  const title = rest ? families.map((family) => family.label).join(', ') : label;
  return { label, title, rest, points, max: Math.max(1, ...heights) };
}

function panelsOf(model: Model, mode: TrendMode): Panel[] {
  const products = model.families.filter((family) => family.isProduct);
  let top = products.filter((family) => family.sum.expected > 0)
    .sort((a, b) => b.sum.expected - a.sum.expected)
    .slice(0, TOP_PANELS);
  if (!top.length) top = products.slice(0, TOP_PANELS);
  const others = model.families.filter((family) => !top.includes(family));
  const panels = top.map((family) => panelOf(model, family.label, [family], mode, false));
  panels.push(panelOf(model, `나머지 ${others.length}개 제품군`, others, mode, true));
  return panels;
}

/** 칸 머리 오른쪽에 적는, 고른 달의 합계. */
function panelMeta(panel: Panel, selected: readonly string[], mode: TrendMode): HTMLElement {
  const chosen = panel.points.filter((point) => selected.includes(point.month));
  const expected = chosen.reduce((total, point) => total + point.expected, 0);
  const actual = chosen.reduce((total, point) => total + point.actual, 0);
  const parts: RichPart[] = mode === 'expected'
    ? ['예상 ', { strong: won(expected) }]
    : ['실제 ', { strong: won(actual) }, mode === 'both' ? ` / 예상 ${won(expected)}` : ''];
  return rich(make('span', 's-pr-tm-meta'), parts);
}

function panelHead(panel: Panel, frame: Frame): HTMLElement {
  const name = make('b', '', panel.label);
  name.title = panel.title;
  const head = make('div', 's-pr-tm-head');
  if (panel.rest && !frame.view.freeScale) head.append(make('span', 's-pr-tm-own', '눈금 따로'));
  head.append(name, panelMeta(panel, frame.model.data.selected_months ?? [], frame.view.choices.tr));
  return head;
}

/** 자료가 있는 마지막 달. 자료가 없으면 빈 글자다. */
function lastMonth(model: Model): string {
  return model.months[model.months.length - 1] ?? '';
}

function noteParts(model: Model, freeScale: boolean): RichPart[] {
  const parts: RichPart[] = freeScale
    ? ['칸마다 세로 눈금이 다릅니다 — ', { b: '모양(오르내림)' }, '을 비교할 때 쓰고, 크기는 칸끼리 비교하지 마세요.']
    : ['상위 5개 칸은 ', { b: '같은 세로 눈금' },
      '이라 막대 높이를 바로 비교할 수 있습니다. 나머지 칸만 합계가 커서 눈금이 따로입니다.'];
  parts.push(' 파란 칠 = 기간 바에서 고른 달.');
  const now = model.today.slice(0, 7);
  if (model.months.includes(now)) {
    parts.push(` ${monthKo(now)}은 진행 중이라 실제가 ${Number(model.today.slice(8, 10))}일까지만 들어 있습니다.`);
  }
  if (lastMonth(model) > now) parts.push(' 이후 달은 시공일이 잡힌 만큼만 예상이 있습니다.');
  return parts;
}

function fillPanels(host: HTMLElement, frame: Frame): void {
  const { model, view, tip } = frame;
  const panels = panelsOf(model, view.choices.tr);
  // 함께 쓰는 눈금은 상위 칸으로만 정한다. '나머지'는 여러 제품군의 합이라 같이 재면 다른 칸이 납작해진다.
  const shared = axisTop(Math.max(1, ...panels.filter((panel) => !panel.rest).map((panel) => panel.max)));
  const selected = model.data.selected_months ?? [];
  const now = model.today.slice(0, 7);
  for (const panel of panels) {
    const chart = make('div', 's-pr-tm-chart');
    // 차트 폭을 재야 해서 화면에 붙인 뒤에 그린다.
    host.append(make('div', 's-pr-tm', [panelHead(panel, frame), chart]));
    const yMax = view.freeScale || panel.rest ? axisTop(panel.max) : shared;
    drawMini(chart, { label: panel.label, points: panel.points, yMax, selected, mode: view.choices.tr, now, tip });
  }
}

export function renderTrend(frame: Frame): void {
  const { root, model, view } = frame;
  const host = find(root, '[data-products-trend]');
  if (!host) return;
  const note = find(root, '[data-products-trend-note]');
  fill(host);
  fill(note);
  const first = model.months[0];
  const last = lastMonth(model);
  if (!first || !last) {
    host.append(make('div', 's-empty', '월별 추이 자료가 없습니다.'));
    return;
  }
  fillPanels(host, frame);
  setText(find(root, '[data-products-trend-sub]'),
    `고른 기간 예상 매출 상위 5개 제품군 + 나머지 · ${monthKo(first, true)} ~ ${monthKo(last, true)}`);
  if (note) rich(note, noteParts(model, view.freeScale));
}

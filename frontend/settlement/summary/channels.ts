/**
 * 판매 채널별 매출. 요약 탭은 실제 · 예상 두 줄 막대와 범례, 분석 탭은 막대 한 줄과 표다.
 * 네이버 몫은 그 채널에 이미 들어 있는 돈이라, 조각 안에 끼워 보일 뿐 합계에 더하지 않는다.
 */

import { find, make, setHidden, setText, tableHead, tableRow, withStyle } from '../lib/dom';
import { formatCount, formatWon, formatWonAsMan, sumOf } from '../lib/money';
import { channelColor, NAVER_COLOR, shareOf, showEmpty } from './model';
import type { BrandChannel, Screen } from './model';
import { averageOf, onHover } from './widgets';

type Measure = 'actual' | 'expected';

const MEASURE_NAMES: Record<Measure, string> = { actual: '실제 매출', expected: '예상 매출' };
const COUNT_NAMES: Record<Measure, string> = { actual: '시공완료', expected: '시공일 잡힌 주문' };

interface Amounts {
  revenue: number;
  count: number;
  naverRevenue: number;
  naverCount: number;
}

interface Segment {
  /** 조각에 붙이는 표지(`data-settlement-channel`). */
  mark: string;
  color: string;
  percent: number;
  text: string;
  /** 이 조각에서 네이버가 차지하는 비중(%). 0 이면 끼우지 않는다. */
  naverPercent: number;
}

function amountsOf(brand: BrandChannel, measure: Measure): Amounts {
  return {
    revenue: brand[`${measure}_revenue`] ?? 0,
    count: brand[`${measure}_count`] ?? 0,
    naverRevenue: brand[`naver_${measure}_revenue`] ?? 0,
    naverCount: brand[`naver_${measure}_count`] ?? 0,
  };
}

function roundedPercent(percent: number): string {
  return percent < 1 ? '1% 미만' : `${Math.round(percent)}%`;
}

/** 네이버 조각 안의 글. 좁으면 이름을 빼고, 더 좁으면 비운다. */
function naverText(percent: number): string {
  if (percent >= 18) return `네이버 (${roundedPercent(percent)})`;
  return percent >= 8 ? `(${roundedPercent(percent)})` : '';
}

/** 막대 조각 하나. 네이버 글이 안 들어갈 만큼 좁으면 채널 글 옆에 붙여 비중이 늘 보이게 한다. */
function makeSegment({ mark, color, percent, text, naverPercent }: Segment): { node: HTMLElement; naver?: HTMLElement } {
  const node = withStyle(make('div', 's-chseg'), { '--s-seg-pct': `${percent.toFixed(2)}%`, '--s-seg-color': color });
  node.setAttribute('data-settlement-channel', mark);
  if (naverPercent <= 0) {
    node.textContent = text;
    return { node };
  }
  const ofWhole = (percent * naverPercent) / 100;
  const inside = naverText(ofWhole);
  const beside = !inside && text ? ` (네이버 ${roundedPercent(ofWhole)})` : '';
  const naver = withStyle(make('span', 's-chseg-inner', inside), { '--s-inner-pct': `${naverPercent.toFixed(2)}%` });
  node.classList.add('s-chseg--host');
  node.append(make('span', 's-chseg-own', text + beside), naver);
  return { node, naver };
}

function segmentText(label: string, percent: number): string {
  const rounded = `${Math.round(percent)}%`;
  if (percent >= 28) return `${label} ${rounded}`;
  return percent >= 10 ? rounded : '';
}

function summarySegment(brand: BrandChannel, index: number, measure: Measure, total: number, tip: Screen['tip']): HTMLElement {
  const amounts = amountsOf(brand, measure);
  const percent = shareOf(amounts.revenue, total);
  const naverPercent = shareOf(amounts.naverRevenue, amounts.revenue);
  const color = channelColor(index);
  const { node, naver } = makeSegment({
    mark: brand.channel ?? '', color, percent, naverPercent, text: segmentText(brand.label, percent),
  });
  const naverValue = formatWon(amounts.naverRevenue);
  onHover(node, tip, `${brand.label} · ${MEASURE_NAMES[measure]}`, [
    { color, value: formatWon(amounts.revenue), label: '매출' },
    { value: `${formatCount(amounts.count)}건`, label: COUNT_NAMES[measure] },
    { value: `${percent.toFixed(1)}%`, label: '비중' },
    ...(naver ? [{ color: NAVER_COLOR, value: naverValue, label: '그중 네이버' }] : []),
  ]);
  naver?.addEventListener('pointermove', (event) => {
    event.stopPropagation(); // 바깥 조각의 풍선말이 덮어쓰지 않게 한다.
    tip.show(event.clientX, event.clientY, `${brand.label} 중 네이버 · ${MEASURE_NAMES[measure]}`, [
      { color: NAVER_COLOR, value: naverValue, label: '매출' },
      { value: `${formatCount(amounts.naverCount)}건`, label: '네이버 주문' },
      { value: `${naverPercent.toFixed(1)}%`, label: `${brand.label} 중` },
      { value: `${shareOf(amounts.naverRevenue, total).toFixed(1)}%`, label: '전체 중' },
    ]);
  });
  return node;
}

function swatch(color: string): HTMLElement {
  return withStyle(make('i', 's-sw'), { '--s-sw-color': color });
}

function legendRows(brand: BrandChannel, index: number, actualTotal: number, expectedTotal: number): HTMLElement[] {
  const actual = amountsOf(brand, 'actual');
  const expected = amountsOf(brand, 'expected');
  const share = (value: number, total: number): string => `${shareOf(value, total).toFixed(1)}%`;
  const rows = [make('div', 's-chrow', [
    swatch(channelColor(index)), make('b', '', brand.label || '미상'),
    `실제 ${formatWon(actual.revenue)} (${share(actual.revenue, actualTotal)}) · `
    + `예상 ${formatWon(expected.revenue)} (${share(expected.revenue, expectedTotal)}) · `
    + `${formatCount(actual.count)} / ${formatCount(expected.count)}건`,
  ])];
  if (expected.naverCount > 0 || actual.naverCount > 0) {
    rows.push(make('div', 's-chrow s-chrow--sub', [
      swatch(NAVER_COLOR), make('b', '', '그중 네이버'),
      `실제 ${formatWon(actual.naverRevenue)} (${brand.label}의 ${share(actual.naverRevenue, actual.revenue)}) · `
      + `예상 ${formatWon(expected.naverRevenue)} · `
      + `${formatCount(actual.naverCount)} / ${formatCount(expected.naverCount)}건`,
    ]));
  }
  return rows;
}

function drawMeasure({ root, tip }: Screen, brands: readonly BrandChannel[], measure: Measure, selector: string): void {
  const total = sumOf(brands, (brand) => brand[`${measure}_revenue`]);
  const segments = brands.flatMap((brand, index) => (
    amountsOf(brand, measure).revenue > 0 ? [summarySegment(brand, index, measure, total, tip)] : []));
  find(root, selector)?.replaceChildren(...segments);
}

export function renderSummaryChannels(screen: Screen): void {
  const { root, data } = screen;
  const brands = data.brand_channels ?? [];
  const actualTotal = sumOf(brands, (brand) => brand.actual_revenue);
  const expectedTotal = sumOf(brands, (brand) => brand.expected_revenue);
  const empty = expectedTotal === 0 && sumOf(brands, (brand) => brand.expected_count) === 0;
  const shown = empty ? [] : brands;
  showEmpty(root, 'channels', empty);
  setHidden(find(root, '[data-settlement-channel-body]'), empty);
  setText(find(root, '[data-settlement-channel-total="actual"]'), empty ? '' : formatWon(actualTotal));
  setText(find(root, '[data-settlement-channel-total="expected"]'), empty ? '' : formatWon(expectedTotal));
  drawMeasure(screen, shown, 'actual', '#foms-settle-channel-bar');
  drawMeasure(screen, shown, 'expected', '#foms-settle-channel-plan-bar');
  find(root, '#foms-settle-channel-legend')?.replaceChildren(
    ...shown.flatMap((brand, index) => legendRows(brand, index, actualTotal, expectedTotal)));
}

/** 분석 탭의 조각. 매출이 하나도 없으면 건수로 나누고, 그때는 금액인 네이버 몫을 끼우지 않는다. */
function analyticsSegment(brand: BrandChannel, index: number, revenueTotal: number, countTotal: number): HTMLElement[] {
  const { revenue, count, naverRevenue } = amountsOf(brand, 'actual');
  const byRevenue = revenueTotal > 0;
  const percent = byRevenue ? shareOf(revenue, revenueTotal) : shareOf(count, countTotal);
  if (percent <= 0) return [];
  const naverPercent = byRevenue ? Math.min(100, shareOf(naverRevenue, revenue)) : 0;
  const { node, naver } = makeSegment({
    mark: brand.label, color: channelColor(index), percent, naverPercent,
    text: percent >= 10 ? `${Math.round(percent)}%` : '',
  });
  if (naver) naver.title = `그중 네이버 ${formatWon(naverRevenue)} (${naverPercent.toFixed(1)}%)`;
  return [node];
}

function tableRows(brand: BrandChannel): HTMLElement[] {
  const { revenue, count, naverRevenue, naverCount } = amountsOf(brand, 'actual');
  const rows = [tableRow([
    brand.label || '미상', formatWonAsMan(revenue), formatCount(count),
    count > 0 ? formatWonAsMan(averageOf(revenue, count)) : '—',
  ])];
  if (naverCount > 0) {
    const naver = tableRow([
      '└ 그중 네이버', formatWonAsMan(naverRevenue), formatCount(naverCount),
      formatWonAsMan(averageOf(naverRevenue, naverCount)),
    ]);
    naver.className = 's-dt-sub';
    naver.cells[0]?.prepend(swatch(NAVER_COLOR));
    rows.push(naver);
  }
  return rows;
}

export function renderAnalyticsChannels({ root, data }: Screen): void {
  const brands = data.brand_channels ?? [];
  const bar = find(root, '#foms-settle-an-channel-bar');
  const table = find(root, '#foms-settle-an-channel-table');
  if (!bar || !table) return;
  const revenueTotal = sumOf(brands, (brand) => brand.actual_revenue);
  const countTotal = sumOf(brands, (brand) => brand.actual_count);
  const empty = revenueTotal === 0 && countTotal === 0;
  const labels = brands.map((brand) => brand.label).join(' · ');
  showEmpty(root, 'an_channels', empty);
  setHidden(table.closest('.s-atbl'), empty);
  setText(find(root, '[data-settlement-an-channel-sub]'),
    revenueTotal > 0 ? `${labels} · 실제 매출(시공완료) 출고가` : '기간 · 건수 기준(매출 0원)');
  bar.replaceChildren(...brands.flatMap((brand, index) => analyticsSegment(brand, index, revenueTotal, countTotal)));
  table.replaceChildren(...(empty ? [] : [
    tableHead(['채널', '매출', '건수', '건당 평균']), make('tbody', '', brands.flatMap(tableRows)),
  ]));
}

/** 날마다의 정산 금액과, 결제한 금액이 정산 금액이 되기까지를 그린다. */

import { fill, make, withStyle } from '../lib/dom';
import { formatCount } from '../lib/money';
import { LAYERS, PREVIOUS_COLOR } from './colors';
import type { Amount, DailyBucket, Dashboard, WaterfallStep } from './model';
import { cardHead, emptyBox, note, signed } from './parts';
import { drawStackChart } from './stack-chart';
import { bucketName, bucketState, isNegative, previousName, signedWonText, wonText } from './text';
import type { Tip, TipLine } from './tooltip';
import { drawWaterfallChart } from './waterfall-chart';

const BENEFIT_NOTE = '혜택 정산의 항목별 상세는 API 가 제공하지 않습니다(스마트스토어센터 엑셀에서만 확인).';

function legendItem(name: string, color: string, shape: 's-ch-lg-rect' | 's-ch-lg-line'): HTMLElement {
  return make('span', 's-ch-lg', [withStyle(make('i', shape), { '--s-ch-key-color': color }), name]);
}

function legend(previous: string): HTMLElement {
  return make('div', 's-ch-legend', [
    ...LAYERS.map(({ label, color }) => legendItem(label, color, 's-ch-lg-rect')),
    legendItem(`${previous} 비교(정산 금액)`, PREVIOUS_COLOR, 's-ch-lg-line'),
  ]);
}

function tipLine(label: string, amount: Amount, color = ''): TipLine {
  return { label, value: wonText(amount), color, negative: isNegative(amount) };
}

function dayLines(row: DailyBucket | undefined, before: DailyBucket | undefined): TipLine[] {
  if (!row) return [];
  const lines = [
    ...LAYERS.map(({ key, label, color }) => tipLine(label, row[key], color)),
    tipLine('정산 금액', row.settle_amount), tipLine('수수료', row.commission),
  ];
  if (!before) return lines;
  return [...lines, { label: `전기 ${before.date}`, value: wonText(before.settle_amount), color: PREVIOUS_COLOR }];
}

/** 그릴 것이 없는 까닭. 모두 0원이면 빈 그림 대신 0원이라고 적는다. */
function emptyReason(daily: readonly DailyBucket[]): string {
  if (!daily.length) return '이 기간에 적재된 정산 일자가 없습니다.';
  if (daily.some((row) => LAYERS.some(({ key }) => row[key]))) return '';
  return `이 기간에 기록된 정산 금액이 모두 0 원입니다 (${formatCount(daily.length)}일).`;
}

export function drawDaily(host: HTMLElement, data: Dashboard, tip: Tip): void {
  const { daily, daily_prev: before } = data;
  const head = cardHead('일별 정산 흐름', '정산 예정일 기준 · 취소·환급은 0선 아래로 그립니다');
  const reason = emptyReason(daily);
  const body = reason ? emptyBox(data.sync, reason) : make('div', 's-ch-chart');
  fill(host, head, legend(previousName(data.range)), body);
  if (reason) return;
  drawStackChart(body, tip, {
    name: '일별 정산 흐름 스택 컬럼 차트',
    groups: daily.map((row) => ({
      name: bucketName(row.date, data.granularity),
      layers: LAYERS.map(({ key, color }) => ({ value: row[key] || 0, color })),
    })),
    line: { color: PREVIOUS_COLOR, values: before.map((row) => row.settle_amount || 0) },
    tip: {
      title: (index) => (daily[index] ? `${daily[index].date}${bucketState(daily[index])}` : ''),
      lines: (index) => dayLines(daily[index], before[index]),
    },
  });
}

function stepLine({ label, amount }: WaterfallStep, last: boolean): HTMLElement {
  return make('div', last ? 's-ch-step s-ch-step--total' : 's-ch-step', [
    make('span', 's-ch-step-lbl', label),
    make('span', signed('s-ch-step-val', amount), last ? wonText(amount) : signedWonText(amount)),
  ]);
}

export function drawFlow(host: HTMLElement, { waterfall, sync }: Dashboard, tip: Tip): void {
  const head = cardHead('정산 구성 (기간 합계)', '결제 정산액에서 차감·가산을 거쳐 정산 금액까지');
  if (!waterfall.length) {
    fill(host, head, emptyBox(sync, '이 기간에 정산 구성 데이터가 없습니다.'));
    return;
  }
  const last = waterfall.length - 1;
  const chart = make('div', 's-ch-chart');
  fill(host, head, chart);
  drawWaterfallChart(chart, tip, '정산 구성 워터폴 차트', waterfall.map(({ key, label, amount }, index) => ({
    label, amount: amount || 0, total: index === last, note: key === 'benefit' ? BENEFIT_NOTE : undefined,
  })));
  host.append(
    make('div', 's-ch-steps', waterfall.map((step, index) => stepLine(step, index === last))),
    note('정산 금액 = 정산 완료액 + 미입금 정산액'),
    note('혜택 정산의 항목별 상세는 네이버 API 가 제공하지 않습니다(스마트스토어센터 엑셀에서만 확인).'),
  );
}

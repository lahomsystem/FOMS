/** 맨 위의 숫자 카드 여섯. 받은 돈과 받을 돈은 절대 더해서 보이지 않는다. */

import { trendLine } from '../lib/chart';
import { make, withStyle } from '../lib/dom';
import { formatCount, isNumber, sumOf } from '../lib/money';
import { DOWN_COLOR, HOLDBACK_COLOR, LAYERS, MATCH_COLOR } from './colors';
import { HOLDBACK_PANEL_ID } from './holdback';
import type { Amount, DailyBucket, Dashboard } from './model';
import { signed } from './parts';
import { previousName, ratioText, signedWonText, wonText } from './text';

/** 앞 기간과 견준 변화. 이보다 작으면 그대로라고 적는다(%). */
const FLAT = 0.05;
const NO_PREVIOUS = '전기 비교 기준 없음';

interface Tile {
  key: string;
  label: string;
  color: string;
  value: string;
  /** 색으로 음수를 알릴 금액. */
  amount?: Amount;
  /** 앞 기간과의 변화. 견줄 수 없으면 `missing` 을 적는다. */
  change?: [now: Amount, before: Amount];
  missing: string;
  sub: string;
  trend?: number[];
}

/** 앞 기간이 0 이거나 음수면 비율을 셈할 수 없다. */
function changeRate(now: Amount, before: Amount): number | null {
  return isNumber(now) && isNumber(before) && before > 0 ? (now / before - 1) * 100 : null;
}

function changeLine({ change, missing }: Tile, previous: string): HTMLElement {
  const rate = change ? changeRate(...change) : null;
  if (rate === null) return make('div', 's-ch-kpi-delta s-ch-flat', missing);
  const text = `${rate >= 0 ? '+' : '-'}${Math.abs(rate).toFixed(1)}%`;
  const against = make('span', '', ` ${previous} 대비`);
  if (Math.abs(rate) < FLAT) return make('div', 's-ch-kpi-delta s-ch-flat', [`= ${text}`, against]);
  if (rate > 0) return make('div', 's-ch-kpi-delta s-ch-up', [`▲ ${text}`, against]);
  return make('div', 's-ch-kpi-delta s-ch-down', [`▼ ${text}`, against]);
}

function tileOf(tile: Tile, previous: string): HTMLElement {
  const middle = make('div', 's-ch-kpi-mid', [make('span', signed('s-ch-kpi-value', tile.amount), tile.value)]);
  if (tile.trend && tile.trend.length > 1) {
    middle.append(make('span', 's-ch-kpi-spark', [trendLine(tile.trend, tile.color, (place) => place.toFixed(1))]));
  }
  const node = make('div', 's-ch-kpi-tile', [
    make('div', 's-ch-kpi-label', tile.label), middle, changeLine(tile, previous), make('div', 's-ch-kpi-sub', tile.sub),
  ]);
  node.setAttribute('data-settlement-ch-kpi', tile.key);
  return withStyle(node, { '--s-ch-fam': tile.color });
}

function trendOf(daily: readonly DailyBucket[], pick: (row: DailyBucket) => Amount): number[] {
  return daily.map((row) => pick(row) || 0);
}

/** 이미 받은 돈과 아직 받지 못한 돈. */
function moneyTiles({ kpi, daily }: Dashboard): Tile[] {
  const [, received, waiting] = LAYERS;
  return [
    {
      key: 'settled', label: '정산 완료액', color: received.color, value: wonText(kpi.settled_amount),
      amount: kpi.settled_amount, change: [kpi.settled_amount, kpi.prev?.settled_amount], missing: NO_PREVIOUS,
      sub: '정산 예정일 창 안 · 완료 처리된 행의 정산 금액(계좌+충전금)',
      trend: trendOf(daily, (row) => (row.completed ? row.settle_amount : 0)),
    },
    {
      key: 'expected', label: '미입금 정산액', color: waiting.color, value: wonText(kpi.expected_amount),
      amount: kpi.expected_amount, change: [kpi.expected_amount, kpi.prev?.expected_amount], missing: NO_PREVIOUS,
      sub: '일별 정산 금액 중 미완료분 · 건별 「정산 예정 금액」과 다름'
        + ` · 계좌 ${wonText(kpi.expected_account_amount)} · 충전금 상계 ${wonText(kpi.expected_charge_amount)}`
        + ` · 입금 방식 미정 ${wonText(kpi.expected_unassigned_amount)}`,
      trend: trendOf(daily, (row) => (row.completed ? 0 : row.settle_amount)),
    },
  ];
}

/** 수수료는 음수로 오므로 크기로 견준다. */
function commissionTiles({ kpi, daily }: Dashboard): Tile[] {
  const paid = sumOf(daily, (row) => row.pay_settle);
  return [
    {
      key: 'commission', label: '수수료 합계', color: DOWN_COLOR, value: wonText(kpi.commission_total),
      amount: kpi.commission_total, missing: NO_PREVIOUS,
      change: [Math.abs(kpi.commission_total ?? 0), Math.abs(kpi.prev?.commission_total ?? 0)],
      sub: '결제·판매·채널 수수료 합 · 네이버가 차감한 금액', trend: trendOf(daily, (row) => row.commission),
    },
    {
      key: 'commission_rate', label: '실효 수수료율', color: DOWN_COLOR, value: ratioText(kpi.commission_rate, 2),
      missing: isNumber(kpi.commission_rate) ? '비율 — 기간 비교 없음' : '분모(결제 정산액)가 0 입니다',
      sub: `분자 ${wonText(kpi.commission_total)} / 분모 ${wonText(paid)}(결제 정산액)`,
    },
  ];
}

function holdbackTile({ kpi, daily, holdback }: Dashboard): Tile {
  const { held, released } = holdback.window;
  const days = holdback.count
    ? `일자별 ${formatCount(holdback.count)}행 — 눌러서 펼치기` : '이 기간에 보류·한도 행이 없습니다';
  return {
    key: 'holdback', label: '보류·한도', color: HOLDBACK_COLOR, value: wonText(kpi.holdback_amount),
    amount: kpi.holdback_amount, change: [kpi.holdback_amount, kpi.prev?.holdback_amount], missing: NO_PREVIOUS,
    sub: `지급 보류 + 정산 한도 초과분 · 창 안 보류 ${wonText(held.amount)}`
      + ` · 해제 ${signedWonText(released.amount)} · ${days}`,
    trend: trendOf(daily, (row) => row.holdback),
  };
}

function matchTile({ kpi }: Dashboard): Tile {
  return {
    key: 'match', label: '주문 매칭률', color: MATCH_COLOR, value: ratioText(kpi.match_rate),
    missing: isNumber(kpi.match_rate) ? '비율 — 기간 비교 없음' : '이 기간에 상품주문 행이 없습니다',
    sub: `FOMS 미연결 ${formatCount(kpi.unmatched_count)}건 · ${wonText(kpi.unmatched_amount)}`
      + `(90일+ ${wonText(kpi.unmatched_aging?.d90_plus?.amount)}) · 워크벤치 대기 ${formatCount(kpi.unmatched_pending_count)}`
      + ` · 수집 전 ${formatCount(kpi.unmatched_unlinked_count)} · 정산 건수 ${formatCount(kpi.case_count)}건`,
  };
}

/** 카드를 단추로 만든다. 마우스와 Enter · 빈칸으로 누른다. */
function makeToggle(tile: HTMLElement, open: boolean, onToggle: () => boolean): void {
  const attributes = { role: 'button', tabindex: '0', 'aria-expanded': String(open), 'aria-controls': HOLDBACK_PANEL_ID };
  for (const [name, value] of Object.entries(attributes)) tile.setAttribute(name, value);
  tile.classList.add('s-ch-kpi-tile--toggle');
  const flip = (): void => tile.setAttribute('aria-expanded', String(onToggle()));
  tile.addEventListener('click', flip);
  tile.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    flip();
  });
}

/** 숫자 카드 여섯. 보류 카드를 누르면 `onToggle` 이 날짜별 표를 여닫고, 열렸는지 돌려준다. */
export function kpiTiles(data: Dashboard, holdbackOpen: boolean, onToggle: () => boolean): HTMLElement {
  const previous = previousName(data.range);
  const holdback = tileOf(holdbackTile(data), previous);
  makeToggle(holdback, holdbackOpen, onToggle);
  return make('div', 's-ch-kpis', [
    ...[...moneyTiles(data), ...commissionTiles(data)].map((tile) => tileOf(tile, previous)),
    holdback, tileOf(matchTile(data), previous),
  ]);
}

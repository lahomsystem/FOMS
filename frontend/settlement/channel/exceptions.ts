/** 사람이 살펴봐야 할 것들. 아직 동기화하지 않았으면 없다고 하지 않고 모른다고 적는다. */

import { make } from '../lib/dom';
import { formatCount } from '../lib/money';
import type { AgingBucket, Dashboard, Kpi, SettlementException } from './model';
import { emptyBox, moneyCell, note } from './parts';
import { dataTable } from './table';
import type { Column } from './table';
import { isNumber, stampText, UNKNOWN, wonText } from './text';

const COLUMNS: readonly Column[] = [
  { key: 'label', title: '사유', kind: 'text' },
  { key: 'date', title: '일자', kind: 'text' },
  { key: 'amount', title: '금액', kind: 'money' },
];

/** 까닭마다의 배지 색. 동기화가 실패하면 화면 전체가 옛 값이라 가장 눈에 띄게 한다. 여기 없는 까닭은 보류 색이다. */
const BADGES: Readonly<Record<string, string>> = {
  SYNC_FAILED: 's-ch-badge--danger',
  UNMATCHED: 's-ch-badge--warn',
  COUNT_MISMATCH: 's-ch-badge--warn',
  AMOUNT_DIFF: 's-ch-badge--warn',
  UNLINKED: 's-ch-badge--info',
  NEGATIVE: 's-ch-badge--muted',
  RETRO: 's-ch-badge--muted',
};

/** 우리 사이트 안의 주소만 잇는다. */
function actionCell(url: string): HTMLElement {
  if (!/^\/[^/]/.test(url)) return make('td', '', [make('span', 's-ch-dash', UNKNOWN)]);
  const link = make('a', 's-ch-link', '열기');
  link.href = url;
  return make('td', '', [link]);
}

function exceptionCells(item: SettlementException): HTMLElement[] {
  const color = BADGES[(item.kind ?? '').toUpperCase()] ?? 's-ch-badge--hold';
  return [
    make('td', '', [make('span', `s-ch-badge ${color}`, item.label || item.kind || '사유 미상')]),
    make('td', '', item.date || UNKNOWN), moneyCell('td', item.amount),
    make('td', '', isNumber(item.age_days) ? `${item.age_days}일` : UNKNOWN), actionCell(item.action_url ?? ''),
  ];
}

function agingText(bucket: AgingBucket | undefined): string {
  return bucket ? `${formatCount(bucket.count)}건 ${wonText(bucket.amount)}` : UNKNOWN;
}

/** 우리 주문과 이어지지 않은 정산이 얼마나 되고 얼마나 묵었는지. */
function unmatchedNotes(kpi: Kpi): HTMLElement[] {
  if (!kpi.unmatched_count) return [];
  const aging = kpi.unmatched_aging ?? {};
  return [
    note(`FOMS 미연결 ${formatCount(kpi.unmatched_count)}건 · ${wonText(kpi.unmatched_amount)}`
      + `(정산 완료 ${wonText(kpi.unmatched_settled_amount)} · 90일+ ${wonText(aging.d90_plus?.amount)})`
      + ` = 워크벤치 대기 ${formatCount(kpi.unmatched_pending_count)}건(링크 있음·주문 미생성 — [열기]가 그 집으로 갑니다)`
      + ` + 수집 전 주문 ${formatCount(kpi.unmatched_unlinked_count)}건(링크 없음 — [열기]가 수집 운영 화면으로 갑니다).`),
    note(`정산 예정일 경과 · 30일 미만 ${agingText(aging.lt30)} · 30~59일 ${agingText(aging.d30_59)}`
      + ` · 60~89일 ${agingText(aging.d60_89)} · 90일+ ${agingText(aging.d90_plus)} · 미래 ${agingText(aging.future)}`),
  ];
}

/** 까닭마다 보이는 줄 수에 한도가 있어, 모두 몇 건인지 함께 적는다. */
function countNotes({ exceptions, exception_totals: totals, exception_cap: cap }: Dashboard): HTMLElement[] {
  if (!totals) return [];
  return [note(`예외 ${formatCount(totals.total)}건 중 ${formatCount(exceptions.length)}건 표시`
    + `(갈래별 상한 ${formatCount(cap)})`)];
}

export function exceptionList(data: Dashboard): HTMLElement[] {
  const { exceptions, sync, kpi } = data;
  if (sync.never) return [emptyBox(sync, '')];
  if (!exceptions.length) {
    return [make('div', 's-ch-empty s-ch-empty--ok', [
      make('b', '', '조치가 필요한 예외가 없습니다 (0건).'),
      make('div', '', `마지막 동기화 ${stampText(sync.last_ok_at) || '시각 미상'} 기준입니다.`),
    ])];
  }
  return [
    ...countNotes(data), ...unmatchedNotes(kpi), dataTable(COLUMNS, ['경과', '조치'], exceptions.map(exceptionCells)),
    note('예외는 조회 구간 전체를 대상으로 계산됩니다. 소급 변경은 값을 덮어쓰지 않고 여기에 남깁니다.'),
  ];
}

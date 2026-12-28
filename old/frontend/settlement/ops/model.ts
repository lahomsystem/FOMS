/** 실무 탭이 주고받는 자료의 꼴과, 화면에 적는 꼴로 바꾸는 작은 셈. */

import { isNumber } from '../lib/money';

export interface NaverSettlement {
  status?: string | null;
  settle_complete_date?: string | null;
  settle_expect_date?: string | null;
  pay_settle_amount?: number | null;
}

export interface Row {
  order_id: number | string;
  customer_name?: string | null;
  channel?: string | null;
  channel_label?: string | null;
  completion_date?: string | null;
  shipping_price?: number | null;
  deposit?: number | null;
  deposit_confirmed?: boolean;
  balance?: number | null;
  overpaid?: number | null;
  paid?: boolean;
  receivable?: boolean;
  elapsed_days?: number | null;
  aging?: string | null;
  aging_label?: string | null;
  cash_receipt_state?: string | null;
  settlement_issued?: boolean;
  /** 네이버 정산을 볼 수 있는 사람의 답에만 들어 있다. */
  naver_settlement?: NaverSettlement | null;
}

export interface Totals {
  receivable_count?: number;
  balance?: number;
  overpaid?: number;
  unknown_completion_count?: number;
}

export interface Bucket {
  code: string;
  label: string;
  count?: number;
  amount?: number;
}

export interface Filters {
  period: string;
  settlement: string;
  channel: string;
  /** 누른 경과일 구간. 빈 글자면 모든 구간이다. */
  bucket: string;
  page: number;
}

/** GET /api/settlement/rows 의 data. */
export interface RowsData {
  filters?: { period: string; settlement: string; channel: string; aging?: string | null };
  page?: number;
  per_page?: number;
  total_count?: number;
  total_pages?: number;
  totals?: Totals;
  rows?: Row[];
  aging_summary?: Bucket[];
  aging_options?: { code: string; label: string }[];
  as_of?: string;
}

/** 실무 탭 하나의 상태. */
export interface Board {
  readonly root: HTMLElement;
  readonly filters: Filters;
  /** '네이버 정산' 칸을 그리는지. 표 머리를 낸 서버의 표식을 그대로 따른다. */
  readonly showChannelColumn: boolean;
  data: RowsData | null;
  /** 저장을 보낸 뒤 목록을 다시 받을 때까지 참이다. 그동안 누른 저장은 보내지 않는다. */
  busy: boolean;
  /** 청구 양식을 연 주문. */
  issueOrderId: string | null;
  load(): Promise<void>;
}

export const NAVER_STATUS: Record<string, { text: string; style: string }> = {
  SETTLED: { text: '정산완료', style: 's-ch-ops-nv--done' },
  PENDING: { text: '정산대기', style: 's-ch-ops-nv--wait' },
  UNMATCHED: { text: '미매칭', style: 's-ch-ops-nv--none' },
};

/** 값이 숫자면 "1,234,000" 으로, 아니면 null 로 돌려준다. 0 과 '값 없음'을 섞지 않는다. */
export function exactWon(value: unknown): string | null {
  return isNumber(value) ? value.toLocaleString('ko-KR') : null;
}

const DAY_KEY = /^(\d{4})-(\d{2})-(\d{2})$/;

/** "연-월-일" 날짜를 "3/5" 꼴로 적는다. */
export function shortDay(day: string | null | undefined): string {
  const match = DAY_KEY.exec(String(day || ''));
  return match ? `${Number(match[2])}/${Number(match[3])}` : '—';
}

/** "연-월-일" 날짜를 "03-05" 꼴로 적는다. */
export function monthDay(day: string | null | undefined): string {
  const match = DAY_KEY.exec(String(day || ''));
  return match ? `${match[2]}-${match[3]}` : '';
}

/** 목록에서 이 주문의 줄을 찾는다. */
export function rowById(board: Board, orderId: string): Row | null {
  return (board.data?.rows || []).find((row) => String(row.order_id) === String(orderId)) || null;
}

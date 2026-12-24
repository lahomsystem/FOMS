/** 실무 탭이 서버와 주고받는 일. */

import { getData, postData, reasonOrStatus, withQuery } from '../lib/api';
import type { Envelope } from '../lib/api';
import { chosenRange } from '../lib/period-range';
import type { Filters, RowsData } from './model';

const ROWS_FALLBACK = '/api/settlement/rows';

/** 화면 틀의 기간 줄이 골라 둔 시공일 범위를 붙여 목록 주소를 만든다. */
export function rowsUrl(root: HTMLElement, filters: Filters): string {
  const { period, settlement, channel, bucket, page } = filters;
  const range = chosenRange(root.closest('[data-settlement-date-range]'));
  return withQuery(root.getAttribute('data-rows-url') || ROWS_FALLBACK, {
    period, settlement, channel, aging: bucket, page, ...(range && { date_from: range.from, date_to: range.to }),
  });
}

function refusalText(response: Response, body: Envelope<unknown> | null): string {
  if (response.status === 403) return '이 목록을 볼 권한이 없습니다. 관리자에게 권한을 요청하세요.';
  return reasonOrStatus(body?.error || body?.message, response);
}

export function fetchRows(url: string): Promise<RowsData> {
  return getData<RowsData>(url, refusalText);
}

function orderUrl(orderId: string, tail: string): string {
  return `/api/orders/${encodeURIComponent(orderId)}/${tail}`;
}

/** 잔금이 들어온 것을 확인했다고 기록한다. */
export async function postBalanceConfirm(orderId: string): Promise<void> {
  await postData(orderUrl(orderId, 'payment-confirm'), { type: 'balance', confirmed: true }, refusalText);
}

/** 부서에 귀속되는 정산 비용을 청구한다. */
export async function postSettlementIssue(
  orderId: string, claim: { department: string; amount: number; reason: string },
): Promise<void> {
  await postData(orderUrl(orderId, 'settlement/issue'), claim, refusalText);
}

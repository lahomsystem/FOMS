/** 실무 탭이 서버와 주고받는 일. 실패 글이 다른 탭과 달라 따로 둔다. */

import type { Filters, RowsData } from './model';

const ROWS_FALLBACK = '/api/settlement/rows';
const DATE_RANGE = /^(\d{4}-\d{2}-\d{2})\.\.(\d{4}-\d{2}-\d{2})$/;

interface Body {
  success?: unknown;
  data?: RowsData;
  error?: unknown;
  message?: unknown;
}

/** 서버가 답은 했지만 받아들이지 않았다. 글은 직원에게 그대로 보여 준다. */
export class Refused extends Error {}

/** 화면 틀의 기간 줄이 골라 둔 시공일 범위를 붙여 목록 주소를 만든다. */
export function rowsUrl(root: HTMLElement, filters: Filters): string {
  const base = root.getAttribute('data-rows-url') || ROWS_FALLBACK;
  const params = [
    `period=${encodeURIComponent(filters.period)}`,
    `settlement=${encodeURIComponent(filters.settlement)}`,
    `channel=${encodeURIComponent(filters.channel)}`,
    `aging=${encodeURIComponent(filters.bucket)}`,
    `page=${encodeURIComponent(filters.page)}`,
  ];
  const shell = root.closest('[data-settlement-date-range]');
  const range = shell && DATE_RANGE.exec(shell.getAttribute('data-settlement-date-range') || '');
  if (range) {
    params.push(`date_from=${encodeURIComponent(range[1] || '')}`);
    params.push(`date_to=${encodeURIComponent(range[2] || '')}`);
  }
  return `${base}${base.indexOf('?') === -1 ? '?' : '&'}${params.join('&')}`;
}

function reasonOf(response: Response, body: Body | null): string {
  if (response.status === 403) return '이 목록을 볼 권한이 없습니다. 관리자에게 권한을 요청하세요.';
  if (body && (body.error || body.message)) return String(body.error || body.message);
  return `서버 응답 오류 (HTTP ${response.status})`;
}

function readBody(response: Response): Promise<Body | null> {
  return (response.json() as Promise<Body | null>).catch(() => null);
}

export async function fetchRows(url: string): Promise<RowsData> {
  const response = await fetch(url, {
    credentials: 'same-origin',
    headers: { Accept: 'application/json' },
  });
  const body = await readBody(response);
  if (!response.ok || !body || body.success !== true || !body.data) {
    throw new Refused(reasonOf(response, body));
  }
  return body.data;
}

async function postJson(url: string, payload: object): Promise<void> {
  const response = await fetch(url, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(payload),
  });
  const body = await readBody(response);
  if (!response.ok || !body || body.success !== true) throw new Refused(reasonOf(response, body));
}

function orderUrl(orderId: string, tail: string): string {
  return `/api/orders/${encodeURIComponent(orderId)}/${tail}`;
}

/** 잔금이 들어온 것을 확인했다고 기록한다. */
export function postBalanceConfirm(orderId: string): Promise<void> {
  return postJson(orderUrl(orderId, 'payment-confirm'), { type: 'balance', confirmed: true });
}

/** 부서에 귀속되는 정산 비용을 청구한다. */
export function postSettlementIssue(
  orderId: string, claim: { department: string; amount: number; reason: string },
): Promise<void> {
  return postJson(orderUrl(orderId, 'settlement/issue'), claim);
}

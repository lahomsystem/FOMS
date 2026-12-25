/** 완료 확인 창이 다루는 방문 날. 나눠 시공하는 줄에는 서버가 `data-visit-date` 를 싣는다. */

import { shiftIso } from '../../shell/dates';

/** 며칠 전 방문까지 뒤늦게 끝낼 수 있나. 서버의 `VISIT_DAY_LOOKBACK_DAYS` 와 같은 값이다. */
const LOOKBACK_DAYS = 13;

function pad(n: number): string {
  return `${n < 10 ? '0' : ''}${n}`;
}

function todayIso(): string {
  const now = new Date();
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

/** 나눠 시공하는 주문의 줄이나 카드. 나눠 시공하지 않으면 null 이다. */
export function splitRow(orderId: string): Element | null {
  return document.querySelector(`[data-visit-date][data-order-id="${orderId}"]`);
}

/** 완료로 남길 날. 줄에 적힌 날을 쓰되, 읽을 수 없거나 오늘보다 뒤이거나 너무 오래됐으면 오늘이다. 서버도 같은 규칙으로 고른다. */
export function visitDate(orderId: string): string {
  const written = splitRow(orderId)?.getAttribute('data-visit-date') ?? '';
  const today = todayIso();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(written) || written > today) return today;
  return written < shiftIso(today, -LOOKBACK_DAYS) ? today : written;
}

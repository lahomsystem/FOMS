/** 도면 알림이 받는 값과, 그 값에서 글과 주소를 뽑는 법. */

import { html } from '../../shell/html';

export const MEASURE_KIND = 'measure_same_day';

export interface AlertData {
  interrupt?: boolean;
  notice?: boolean;
  notification_id?: string | number;
  id?: string | number;
  alert_kind?: string;
  notification_type?: string;
  deep_link_url?: string;
  order_url?: string;
  order_id?: string | number;
  orderId?: string | number;
  title?: string;
  message?: string;
  customer_name?: string;
  created_by_name?: string;
  actor_name?: string;
  time?: string;
  area?: string;
  manager?: string;
  added_by?: string;
  added_at?: string;
}

export const esc = (value: unknown): string => html`${value == null ? '' : String(value)}`.text;

/** 같은 곳의 ERP 주소만 받는다. `javascript:` 와 바깥 주소를 막는다. */
export function safeOrderUrl(value: unknown): string {
  return String(value || '').indexOf('/erp/') === 0 ? String(value) : '';
}

/** 서버가 정한 주소만 쓴다. 없으면 알림 여는 길로 간다. 그 길은 서버가 받는 사람에 맞춰 넘긴다. */
export function deepLink(data: AlertData): string {
  const id = data.notification_id || data.id;
  return safeOrderUrl(data.deep_link_url) || (id ? `/erp/notifications/${encodeURIComponent(id)}/open` : '');
}

export function shortTime(value: unknown): string {
  const text = String(value || '').replace('T', ' ');
  return /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}/.test(text) ? text.slice(0, 16) : text;
}

export const keyOf = (data: AlertData): string => String(data.notification_id || data.id || '');

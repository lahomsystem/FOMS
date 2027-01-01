/** 지금 열린 주문과 서버 부르기. */

import { reasonText } from '../../shell/api';

export type IssueCode = 'missing' | 'damaged' | 'short';

export interface PackingItem {
  key: string;
  label: string;
  qty?: number;
  checked?: boolean;
  issue?: IssueCode | null;
  by_name?: string | null;
  at?: string | null;
}

export interface PackingData {
  items?: PackingItem[];
  total?: number;
  checked_count?: number;
  /** 이 사람이 체크할 수 있는 공장들. 빈 목록이면 보기만 하고, 칸이 없으면 체크할 수 있다. */
  can_check?: string[];
  departed_at?: string | null;
  departed_by_name?: string | null;
}

export type PackingChange =
  | { updates: { key: string | undefined; checked?: boolean; issue?: string | null }[] }
  | { add: { label: string; qty: number } }
  | { departed: true };

/** 화면이 보고 누른 줄의 주문. 줄 열쇠는 주문이 달라도 같아서, 서버가 이것으로 다른 주문의 줄을 가려낸다. */
export type RowsOf = { order_id: string | null | undefined };

interface PackingAnswer {
  success?: boolean;
  data?: PackingData | null;
  error?: string;
  message?: string;
}

interface SheetState {
  orderId: string | null;
  trigger: Element | null;
  items: PackingItem[];
  date: string;
  /** 창을 열 때마다 꺼 두고, 서버가 체크해도 된다고 답한 뒤에만 켠다. */
  canCheck: boolean;
  /** 다른 주문이나 같은 주문의 다른 날을 열 때마다 오른다. 누른 단추와 적던 칸을 되돌릴 때 본다. */
  turn: number;
  /** 지금 그려 둔 줄이 어느 주문의 것인지. */
  rowsOf: string | null;
  /** 마지막으로 받은 개수와 출발 보고. 아직 받지 못했으면 null. */
  counts: Counts | null;
}

export interface Counts {
  checked: number;
  total: number;
  departedAt?: string | null;
  departedByName?: string | null;
}

export const state: SheetState = {
  orderId: null, trigger: null, items: [], date: '', canCheck: false, turn: 0, rowsOf: null, counts: null,
};

export function apiUrl(orderId: string): string {
  return '/api/erp/shipment/packing/' + encodeURIComponent(orderId) + (state.date ? '?date=' + encodeURIComponent(state.date) : '');
}

/** 답이 왔을 때 그 주문의 그 날 목록이 열려 있는지. 아니면 앞 주문의 답이라 버린다. */
export function isShowing(url: string): boolean {
  return !!state.orderId && apiUrl(state.orderId) === url;
}

/** 저장만 공용 저장 함수로 보낸다. 끊긴 저장을 기기에 모아 두지는 않으므로, 끊기면 저장되지 않고 창에 까닭이 남는다. */
export async function request(orderId: string, options: RequestInit): Promise<PackingData> {
  const isWrite = (options.method || 'GET').toUpperCase() !== 'GET';
  const { fomsWriteFetch } = window as Window & { fomsWriteFetch?: typeof fetch };
  const doFetch = isWrite && fomsWriteFetch ? fomsWriteFetch : fetch;
  const res = await doFetch(apiUrl(orderId), {
    credentials: 'same-origin',
    headers: { 'X-Requested-With': 'XMLHttpRequest' },
    ...options,
  }).catch(() => { throw new Error('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'); });
  const data = await res.json().catch(() => ({})) as PackingAnswer;
  if (!res.ok || !data.success) {
    throw new Error(reasonText(data.error) || data.message || '요청에 실패했습니다.');
  }
  return data.data || {};
}

/** 공장마다 나눈 창에서 지금 열린 주문과 서버 부르기. */
import { request } from '../list/requests';
import type { PackingData, PackingItem, RowsOf } from '../list/requests';

export interface FactoryItem extends PackingItem {
  factory?: number;
}

export interface FactoryGroup {
  factory: number;
  label: string;
  checked: number;
  total: number;
  can_check?: boolean;
  /** false 면 아직 다 만들지 않아 상차 완료를 누를 수 없다. */
  made?: boolean;
  loaded?: { at?: string | null; by_name?: string | null } | null;
}

export interface FactoryData extends PackingData {
  /** 어느 주문의 자료인지. 서버 답에는 없고 `call` 이 적는다. */
  order_id?: string | null;
  /** 'factory' 가 아니면 공장마다 나눈 주문이 아니다. */
  layout?: string;
  items?: FactoryItem[];
  groups?: FactoryGroup[];
  /** 공장을 나누기 전에 체크해 둔 줄 수. */
  legacy_count?: number;
}

export type FactoryChange =
  | { updates: { key: string | null; checked?: boolean; issue?: string | null }[] }
  | { add: { label: string; qty: number; factory?: number } }
  | { loaded: number };

interface FactoryState {
  id: string | null;
  trigger: Element | null;
  data: FactoryData | null;
}

export const state: FactoryState = { id: null, trigger: null, data: null };

/** 목록 창과 같은 주소를 쓴다. 이 창은 날짜를 정하지 않으므로 주소에 날짜가 붙지 않는다. */
export async function call(change?: FactoryChange): Promise<FactoryData> {
  const id = state.id as string;
  const body: RowsOf = { order_id: state.data?.order_id, ...change };
  const options: RequestInit = change
    ? {
      method: 'POST',
      headers: { 'X-Requested-With': 'XMLHttpRequest', 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }
    : { method: 'GET' };
  return { ...await request(id, options) as FactoryData, order_id: id };
}

/** 지도 화면이 함께 쓰는 값. 지금 보이는 주문과 고른 주문을 기억한다. */
import type { MapOrder } from '../kakao/state';

/** 목록에 보이는 주문. 주소를 좌표로 바꾸지 못했거나 아직 바꾸는 중이면 좌표가 없다. */
export interface ListOrder extends Omit<MapOrder, 'latitude' | 'longitude'> {
  latitude?: number | null;
  longitude?: number | null;
  /** 주소를 좌표로 바꾼 결과. 실패는 `failed`, 바꾸는 중은 `pending` 이다. */
  conversion_status?: string | null;
  as_billing_badge?: string | null;
}

/** 주문 상태를 화면에 적는 이름. */
export const STATUS_NAMES: Readonly<Record<string, string>> = {
  RECEIVED: '접수',
  MEASURE: '실측',
  MEASURED: '실측',
  DRAWING: '도면',
  CONFIRM: '고객컨펌',
  PRODUCTION: '생산',
  CONSTRUCTION: '시공',
  CS: 'CS',
  SCHEDULED: '설치 예정',
  SHIPPED_PENDING: '출고 예정',
  COMPLETED: '완료',
  AS_RECEIVED: 'AS 접수',
  AS: 'AS 처리중',
  AS_COMPLETED: 'AS 완료',
};

export let currentOrders: ListOrder[] = [];
export let selectedOrderId: number | null = null;

export function setCurrentOrders(orders: ListOrder[]): void {
  currentOrders = orders;
}

export function setSelectedOrderId(orderId: number | null): void {
  selectedOrderId = orderId;
}

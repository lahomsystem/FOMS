/** 목록이나 지도에서 주문 상세를 연다. */

interface Collapse {
  show(): void;
}

type WithDetail = Window & {
  loadOrderDetail?: (orderId: number) => unknown;
  bootstrap?: { Collapse?: { getOrCreateInstance(element: Element, options: { toggle: boolean }): Collapse } };
};

/**
 * 목록에서는 주문 줄 아래의 접는 칸을 펴고, 그 화면의 스크립트가 내용을 채운다.
 * `loadOrderDetail` 은 떠난 화면의 것이 남아 있을 수 있어 접는 칸이 없을 때만 부른다.
 */
export function openOrderDetail(orderId: number): void {
  const { bootstrap, loadOrderDetail } = window as unknown as WithDetail;
  const fold = document.getElementById(`order-detail-collapse-${orderId}`);
  if (fold) bootstrap?.Collapse?.getOrCreateInstance(fold, { toggle: false }).show();
  else loadOrderDetail?.(orderId);
}

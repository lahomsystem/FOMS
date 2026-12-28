/** 다른 화면과 전화로 가는 주소. */

/** 주문을 여는 주소. PC 는 주문 창으로, 휴대폰은 휴대폰 주문 화면으로 간다. */
export function orderAddress(id: number, on: 'phone' | 'desk', isAs = false): string {
  if (on === 'phone') return `/erp/orders/${id}/mobile`;
  return `/edit/${id}?open=erp-order${isAs ? '&focus=as-drawing' : ''}`;
}

export function phoneAddress(phone: string): string {
  return `tel:${phone.replace(/[^\d+]/g, '')}`;
}

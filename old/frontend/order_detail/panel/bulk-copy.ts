/** 고른 주문을 새 주문번호로 복사한다. */
import { postJson } from './post';

interface CopyAnswer {
  success?: boolean;
  message?: string;
  orders?: { new_order_id?: number }[];
}

/** 하나만 복사했으면 새 주문을 바로 열고, 여럿이면 번호를 알리고 목록을 다시 연다. */
function showCopied(orders: { new_order_id?: number }[]): void {
  const only = orders.length === 1 ? orders[0]?.new_order_id : undefined;
  if (only) {
    window.location.href = `/edit/${encodeURIComponent(only)}?open=erp-order`;
    return;
  }
  alert(`주문 복사 완료: ${orders.map((order) => `#${order.new_order_id}`).join(', ')}`);
  window.location.reload();
}

export async function copyPicked(button: HTMLButtonElement, orderIds: string[]): Promise<void> {
  if (orderIds.length === 0) {
    alert('복사할 주문을 선택하세요.');
    return;
  }
  if (!confirm(`선택한 ${orderIds.length}건을 새 주문번호로 복사하시겠습니까?`)) return;
  button.disabled = true;
  try {
    const { ok, data } = await postJson<CopyAnswer | null>('/api/orders/copy', { order_ids: orderIds });
    if (ok && data?.success) showCopied(Array.isArray(data.orders) ? data.orders : []);
    else alert(data?.message || '주문 복사에 실패했습니다.');
  } catch {
    alert('요청 중 오류가 발생했습니다.');
  } finally {
    button.disabled = false;
  }
}

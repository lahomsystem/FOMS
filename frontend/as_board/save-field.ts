/** 주문의 값 하나를 저장한다. */

export async function saveOrderFieldDirect<Saved extends { success?: boolean; message?: string }>(
  orderId: string,
  fieldName: string,
  newValue: unknown,
): Promise<Saved> {
  const res = await fetch('/api/update_order_field', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ order_id: orderId, field_name: fieldName, new_value: newValue }),
  });
  const data = (await res.json()) as Saved;
  if (!data.success) throw new Error(data.message || '주문 정보 저장 실패');
  return data;
}

/** 주문의 값 하나를 저장한다. */

/** 주문의 값을 저장했을 때 오는 답. 바뀐 값만 들어 있다. */
export interface OrderAnswer {
  success?: boolean;
  message?: string;
  skipped?: boolean;
  as_pending?: boolean;
  status?: string;
  status_label?: string;
  as_visit_date?: string | null;
  as_completed_date?: string | null;
  sales_delivery?: boolean;
  as_blueprint?: boolean;
  construction_workers?: unknown;
  normalized_value?: unknown;
}

export async function saveOrderFieldDirect(orderId: string, fieldName: string, newValue: unknown): Promise<OrderAnswer> {
  const res = await fetch('/api/update_order_field', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ order_id: orderId, field_name: fieldName, new_value: newValue }),
  });
  const data = (await res.json()) as OrderAnswer;
  if (!data.success) throw new Error(data.message || '주문 정보 저장 실패');
  return data;
}

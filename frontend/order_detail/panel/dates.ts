/** 목록에서 실측일과 시공일을 바로 고친다. 잘못 누른 것이 저장되지 않게 먼저 묻는다. */
import { postJson } from './post';

const FIELD_LABELS = new Map([['measurement_date', '실측일'], ['scheduled_date', '시공일']]);

async function saveDate(input: HTMLInputElement, orderId: string, field: string): Promise<void> {
  const value = (input.value || '').trim();
  const before = input.getAttribute('data-prev-value') || '';
  const label = FIELD_LABELS.get(field) ?? field;
  const question = value ? `${label}을(를) ${value}(으)로 변경하시겠습니까?` : `${label}을(를) 비우시겠습니까?`;
  if (!window.confirm(question)) {
    input.value = before;
    return;
  }
  try {
    const { data } = await postJson<{ success?: boolean; message?: string }>(
      '/api/update_order_field', { order_id: parseInt(orderId, 10), field, value }
    );
    if (data.success) {
      input.setAttribute('data-prev-value', value);
      return;
    }
    alert(data.message || '저장에 실패했습니다.');
  } catch {
    alert('요청 중 오류가 발생했습니다.');
  }
  input.value = before;
}

export function wireDateInputs(): void {
  document.querySelectorAll<HTMLInputElement>('.erp-dashboard-date-input').forEach((input) => {
    input.addEventListener('change', () => {
      const orderId = input.getAttribute('data-order-id');
      const field = input.getAttribute('data-field');
      if (orderId && field) void saveDate(input, orderId, field);
    });
    input.setAttribute('data-prev-value', input.value || '');
  });
}

/** 미결 단추와 도면 표시를 누르면 저장한다. */
import { applyOrderUiFromResponse } from './apply-response';
import { closestOf } from './listen';
import { buildOptimisticAsPendingPayload } from './marks';
import { findInOrderScopes, orderIdOf } from './orders';
import type { OrderAnswer } from './save-field';
import { saveOrderFieldDirect } from './save-field';
import { errorText, showFeedback } from './state';

async function sendPending(orderId: string, isPending: boolean): Promise<OrderAnswer> {
  const res = await fetch('/api/update_order_field', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ order_id: orderId, field_name: 'as_pending', new_value: isPending ? '1' : '0' }),
  });
  return (await res.json()) as OrderAnswer;
}

/** 답을 기다리지 않고 먼저 바꿔 그린다. 저장이 안 되면 되돌린다. */
export async function onPendingClick(e: MouseEvent): Promise<void> {
  const btn = closestOf<HTMLButtonElement>(e, '.as-pending-btn');
  const orderId = orderIdOf(btn);
  if (!btn || !orderId) return;
  e.preventDefault();
  const wasPending = btn.dataset.asPending === '1';
  const paint = (answer: OrderAnswer): void => applyOrderUiFromResponse(orderId, answer, { updatedField: 'as_pending' });
  paint(buildOptimisticAsPendingPayload(orderId, !wasPending));
  btn.disabled = true;
  try {
    const data = await sendPending(orderId, !wasPending);
    btn.disabled = false;
    if (data.success) {
      paint(data);
      showFeedback(wasPending ? '미결 표시를 해제했습니다.' : '미결로 표시했습니다.');
    } else {
      paint(buildOptimisticAsPendingPayload(orderId, wasPending));
      showFeedback('저장 실패: ' + (data.message || ''), true);
    }
  } catch {
    btn.disabled = false;
    paint(buildOptimisticAsPendingPayload(orderId, wasPending));
    showFeedback('네트워크 오류가 발생했습니다.', true);
  }
}

export async function onBlueprintChange(e: Event): Promise<void> {
  const checkbox = closestOf<HTMLInputElement>(e, '.as-blueprint-checkbox');
  const orderId = orderIdOf(checkbox);
  if (!checkbox || !orderId) return;
  const nextChecked = checkbox.checked;
  const related = findInOrderScopes<HTMLInputElement>(orderId, '.as-blueprint-checkbox');
  const check = (checked: boolean): void => related.forEach((input) => { input.checked = checked; });
  const disable = (disabled: boolean): void => related.forEach((input) => { input.disabled = disabled; });
  if (!window.confirm(nextChecked ? 'AS도면 확인으로 표시할까요?' : 'AS도면 확인을 해제할까요?')) {
    check(!nextChecked);
    return;
  }
  check(nextChecked);
  disable(true);
  try {
    const data = await saveOrderFieldDirect(orderId, 'as_blueprint', nextChecked);
    applyOrderUiFromResponse(orderId, data, { updatedField: 'as_blueprint' });
    showFeedback('AS도면 여부가 저장되었습니다.');
  } catch (err) {
    check(!nextChecked);
    showFeedback('저장 실패: ' + errorText(err), true);
  } finally {
    disable(false);
  }
}

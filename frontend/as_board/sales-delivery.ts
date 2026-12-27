/** 영업 택배로 보낼 건인지 켜고 끈다. */
import { applyOrderUiFromResponse } from './apply-response';
import { buildAsDashboardUrl } from './config';
import { flushDateFieldIfNeeded } from './date-fields';
import { closestOf } from './listen';
import { getDateInputsForOrder, orderIdOf } from './orders';
import { saveOrderFieldDirect } from './save-field';
import { errorText, showFeedback } from './state';

/** 바꾼 뒤 옮겨 갈 탭. 완료한 건은 켜든 끄든 완료 탭에 남는다. */
function tabAfter(isCompleted: boolean, isActive: boolean): string {
  if (isCompleted) return 'completed';
  return isActive ? 'sales_delivery' : 'incomplete';
}

export async function onSalesDeliveryClick(e: MouseEvent): Promise<void> {
  const button = closestOf<HTMLButtonElement>(e, '.as-sales-delivery-btn');
  if (!button) return;
  e.preventDefault();
  const orderId = orderIdOf(button);
  if (!orderId) {
    showFeedback('영업/택배 분류 대상을 찾지 못했습니다.', true);
    return;
  }
  const wasDisabled = button.disabled;
  const isActive = button.dataset.salesDeliveryActive !== '1';
  const completedInput = getDateInputsForOrder(orderId, 'as_completed_date')[0] ?? null;
  button.disabled = true;
  try {
    await flushDateFieldIfNeeded(completedInput, { silent: true, redirectAfterComplete: false });
    const tab = tabAfter(Boolean(completedInput?.value), isActive);
    const data = await saveOrderFieldDirect(orderId, 'sales_delivery', isActive);
    applyOrderUiFromResponse(orderId, data, { updatedField: 'sales_delivery' });
    window.location.href = buildAsDashboardUrl({
      tab, status: tab === 'completed' ? 'AS_COMPLETED' : null, focus_order: orderId,
    });
  } catch (error) {
    button.disabled = wasDisabled;
    showFeedback(errorText(error) || '영업/택배 분류 중 오류가 발생했습니다.', true);
  }
}

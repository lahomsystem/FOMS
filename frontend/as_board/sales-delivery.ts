/** 영업 택배로 보낼 건인지 켜고 끈다. */
import { applyOrderUiFromResponse } from './apply-response';
import { buildAsDashboardUrl } from './config';
import { flushDateFieldIfNeeded } from './date-fields';
import { getDateInputsForOrder, orderIdOf } from './orders';
import { saveOrderFieldDirect } from './save-field';
import { showFeedback } from './state';

async function onSalesDeliveryClick(e) {
  const btn = e.target.closest('.as-sales-delivery-btn');
  if (!btn) return;
  e.preventDefault();

  // 토글은 타임라인 헤더 소속이라 구 리치에디터 조상이 없다 — 행 컨테이너에서 역참조한다.
  const orderId = orderIdOf(btn);
  if (!orderId) {
    showFeedback('영업/택배 분류 대상을 찾지 못했습니다.', true);
    return;
  }

  const prevDisabled = btn.disabled;
  const wasActive = btn.dataset.salesDeliveryActive === '1';
  // 완료일 입력은 확장 행/상세 밖(행·카드 본문)에 있으므로 order_id로 문서 전역에서 찾는다.
  const completedInput = getDateInputsForOrder(orderId, 'as_completed_date')[0];
  btn.disabled = true;
  try {
    await flushDateFieldIfNeeded(completedInput, { silent: true, redirectAfterComplete: false });
    const baseTab = completedInput && completedInput.value ? 'completed' : 'incomplete';
    const nextActive = !wasActive;
    const targetTab = nextActive ? (baseTab === 'completed' ? 'completed' : 'sales_delivery') : baseTab;
    const data = await saveOrderFieldDirect(orderId, 'sales_delivery', nextActive);
    applyOrderUiFromResponse(orderId, data, { updatedField: 'sales_delivery' });
    window.location.href = buildAsDashboardUrl({
      tab: targetTab,
      status: targetTab === 'completed' ? 'AS_COMPLETED' : null,
      focus_order: orderId,
    });
  } catch (err) {
    btn.disabled = prevDisabled;
    showFeedback(String(err?.message || err || '영업/택배 분류 중 오류가 발생했습니다.'), true);
  }
}

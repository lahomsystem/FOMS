/** 미결 단추와 도면 표시를 누르면 저장한다. */
import { applyOrderUiFromResponse } from './apply-response';
import { buildOptimisticAsPendingPayload, revertAsPendingAfterFailedRequest } from './marks';
import { findInOrderScopes, orderIdOf } from './orders';
import { saveOrderFieldDirect } from './save-field';
import { showFeedback } from './state';

// AS 미결 버튼 클릭: 미결 ↔ 미결 해제 토글 (낙관적 UI 후 서버와 동기화)
function onPendingClick(e) {
  const btn = e.target && e.target.closest('.as-pending-btn');
  const orderId = orderIdOf(btn);
  if (!btn || !orderId) return;
  e.preventDefault();
  const originallyPending = btn.dataset.asPending === '1';
  const nextPending = !originallyPending;
  applyOrderUiFromResponse(orderId, buildOptimisticAsPendingPayload(orderId, nextPending), { updatedField: 'as_pending' });
  btn.disabled = true;
  fetch('/api/update_order_field', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ order_id: orderId, field_name: 'as_pending', new_value: nextPending ? '1' : '0' })
  })
    .then(function (res) { return res.json(); })
    .then(function (data) {
      btn.disabled = false;
      if (data.success) {
        applyOrderUiFromResponse(orderId, data, { updatedField: 'as_pending' });
        showFeedback(originallyPending ? '미결 표시를 해제했습니다.' : '미결로 표시했습니다.');
      } else {
        applyOrderUiFromResponse(orderId, revertAsPendingAfterFailedRequest(orderId, originallyPending), { updatedField: 'as_pending' });
        showFeedback('저장 실패: ' + (data.message || ''), true);
      }
    })
    .catch(function () {
      btn.disabled = false;
      applyOrderUiFromResponse(orderId, revertAsPendingAfterFailedRequest(orderId, originallyPending), { updatedField: 'as_pending' });
      showFeedback('네트워크 오류가 발생했습니다.', true);
    });
}

function onBlueprintChange(e) {
  const checkbox = e.target && e.target.closest('.as-blueprint-checkbox');
  const orderId = orderIdOf(checkbox);
  if (!checkbox || !orderId) return;

  const nextChecked = checkbox.checked;
  const relatedCheckboxes = findInOrderScopes(orderId, '.as-blueprint-checkbox');
  const confirmed = window.confirm(
    nextChecked
      ? 'AS도면 확인으로 표시할까요?'
      : 'AS도면 확인을 해제할까요?'
  );
  if (!confirmed) {
    relatedCheckboxes.forEach((input) => {
      input.checked = !nextChecked;
    });
    return;
  }

  relatedCheckboxes.forEach((input) => {
    input.checked = nextChecked;
    input.disabled = true;
  });

  saveOrderFieldDirect(orderId, 'as_blueprint', nextChecked)
    .then((data) => {
      applyOrderUiFromResponse(orderId, data, { updatedField: 'as_blueprint' });
      showFeedback('AS도면 여부가 저장되었습니다.');
    })
    .catch((err) => {
      relatedCheckboxes.forEach((input) => {
        input.checked = !nextChecked;
      });
      showFeedback('저장 실패: ' + String(err?.message || err || ''), true);
    })
    .finally(() => {
      relatedCheckboxes.forEach((input) => {
        input.disabled = false;
      });
    });
}

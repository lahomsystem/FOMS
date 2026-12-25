/** 방문일 · 완료일을 저장한다. 저장하는 동안 다시 바꾸면 마지막 값만 남긴다. */
import { applyOrderUiFromResponse } from './apply-response';
import { buildAsDashboardUrl, currentAsTab } from './config';
import { syncDateFieldInputs, syncDateFieldVisuals } from './date-tiles';
import { orderIdOf } from './orders';
import { showFeedback } from './state';

const dateFieldSaveState = new Map();

export function getDateFieldSaveState(input) {
  const key = `${orderIdOf(input)}:${input.dataset.field}`;
  let state = dateFieldSaveState.get(key);
  if (!state) {
    state = {
      savedValue: input.value || '',
      pendingValue: null,
      pendingSavePromise: null,
    };
    dateFieldSaveState.set(key, state);
  }
  return state;
}

function hasPendingDateFieldChange(input) {
  if (!input) return false;
  const state = getDateFieldSaveState(input);
  return (input.value || '') !== state.savedValue;
}

export async function saveDateField(input, options = {}) {
  const silent = options.silent === true;
  const redirectAfterComplete = options.redirectAfterComplete === true;
  const orderId = orderIdOf(input);
  const fieldName = input.dataset.field;
  const state = getDateFieldSaveState(input);
  const value = input.value || '';
  if (value === state.savedValue) {
    return { success: true, skipped: true };
  }
  if (state.pendingSavePromise && state.pendingValue === value) {
    return state.pendingSavePromise;
  }
  input.style.backgroundColor = '#fff3cd';
  syncDateFieldVisuals(orderId, fieldName, value);
  const requestPromise = fetch('/api/update_order_field', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      order_id: orderId,
      field_name: fieldName,
      new_value: value
    })
  })
    .then(res => res.json())
    .then(data => {
      if (!data.success) {
        throw new Error(data.message || '날짜 저장 실패');
      }
      syncDateFieldInputs(orderId, fieldName, value);
      applyOrderUiFromResponse(orderId, data, { updatedField: fieldName });
      if (!silent) {
        showFeedback(fieldName === 'as_completed_date' ? '완료일이 저장되었습니다.' : '방문일이 저장되었습니다.');
      }
      if (redirectAfterComplete && fieldName === 'as_completed_date') {
        if (value && currentAsTab === 'sales_delivery') {
          window.location.href = buildAsDashboardUrl({
            tab: 'completed',
            status: 'AS_COMPLETED',
            focus_order: orderId,
          });
        } else if (!value && currentAsTab === 'completed') {
          window.location.href = buildAsDashboardUrl({
            tab: 'incomplete',
            status: 'AS_RECEIVED',
            focus_order: orderId,
          });
        }
      }
      return data;
    })
    .catch(err => {
      if (!silent) {
        const msg = err && err.message ? err.message : '네트워크 오류가 발생했습니다.';
        showFeedback('저장 실패: ' + msg, true);
      }
      syncDateFieldInputs(orderId, fieldName, state.savedValue || '');
      throw err;
    })
    .finally(() => {
      input.style.backgroundColor = '';
      if (state.pendingSavePromise === requestPromise) {
        state.pendingSavePromise = null;
        state.pendingValue = null;
      }
    });
  state.pendingValue = value;
  state.pendingSavePromise = requestPromise;
  return requestPromise;
}

export async function flushDateFieldIfNeeded(input, options = {}) {
  if (!input || !hasPendingDateFieldChange(input)) {
    return null;
  }
  return saveDateField(input, options);
}

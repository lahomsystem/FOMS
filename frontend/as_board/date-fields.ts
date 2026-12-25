/** 방문일 · 완료일을 저장한다. 저장하는 동안 다시 바꾸면 마지막 값만 남긴다. */
import { applyOrderUiFromResponse } from './apply-response';
import { buildAsDashboardUrl, currentAsTab } from './config';
import { syncDateFieldInputs, syncDateFieldVisuals } from './date-tiles';
import { orderIdOf } from './orders';
import type { OrderAnswer } from './save-field';
import { messageOf, showFeedback } from './state';

interface SaveState {
  savedValue: string;
  pendingValue: string | null;
  pendingSavePromise: Promise<OrderAnswer> | null;
}

export interface SaveOptions {
  /** 저장했다는 알림을 띄우지 않는다. */
  silent?: boolean;
  /** 완료일이 바뀌어 다른 탭으로 옮겨 간 주문을 따라간다. */
  redirectAfterComplete?: boolean;
}

const dateFieldSaveState = new Map<string, SaveState>();

export function getDateFieldSaveState(input: HTMLInputElement): SaveState {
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

function hasPendingDateFieldChange(input: HTMLInputElement | null): boolean {
  if (!input) return false;
  const state = getDateFieldSaveState(input);
  return (input.value || '') !== state.savedValue;
}

/** 영업/택배 탭에서 완료하면 완료 탭으로, 완료 탭에서 비우면 미완료 탭으로 간다. */
function followMovedOrder(orderId: string, completedDate: string): void {
  if (completedDate && currentAsTab === 'sales_delivery') {
    window.location.href = buildAsDashboardUrl({ tab: 'completed', status: 'AS_COMPLETED', focus_order: orderId });
  } else if (!completedDate && currentAsTab === 'completed') {
    window.location.href = buildAsDashboardUrl({ tab: 'incomplete', status: 'AS_RECEIVED', focus_order: orderId });
  }
}

async function sendDate(orderId: string, fieldName: string, value: string): Promise<OrderAnswer> {
  const res = await fetch('/api/update_order_field', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ order_id: orderId, field_name: fieldName, new_value: value }),
  });
  const data = (await res.json()) as OrderAnswer;
  if (!data.success) throw new Error(data.message || '날짜 저장 실패');
  return data;
}

function showSaved(orderId: string, fieldName: string, value: string, data: OrderAnswer, options: SaveOptions): void {
  const isCompletedDate = fieldName === 'as_completed_date';
  syncDateFieldInputs(orderId, fieldName, value);
  applyOrderUiFromResponse(orderId, data, { updatedField: fieldName });
  if (!options.silent) showFeedback(isCompletedDate ? '완료일이 저장되었습니다.' : '방문일이 저장되었습니다.');
  if (options.redirectAfterComplete && isCompletedDate) followMovedOrder(orderId, value);
}

export async function saveDateField(input: HTMLInputElement, options: SaveOptions = {}): Promise<OrderAnswer> {
  const orderId = orderIdOf(input);
  const fieldName = input.dataset.field || '';
  const state = getDateFieldSaveState(input);
  const value = input.value || '';
  if (value === state.savedValue) return { success: true, skipped: true };
  if (state.pendingSavePromise && state.pendingValue === value) return state.pendingSavePromise;
  input.style.backgroundColor = '#fff3cd';
  syncDateFieldVisuals(orderId, fieldName, value);
  const requestPromise = sendDate(orderId, fieldName, value)
    .then((data) => {
      showSaved(orderId, fieldName, value, data, options);
      return data;
    })
    .catch((err: unknown) => {
      if (!options.silent) showFeedback('저장 실패: ' + (messageOf(err) || '네트워크 오류가 발생했습니다.'), true);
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

/** 칸에 적었지만 아직 저장하지 않은 날짜가 있으면 저장한다. */
export async function flushDateFieldIfNeeded(
  input: HTMLInputElement | null,
  options: SaveOptions = {},
): Promise<OrderAnswer | null> {
  if (!input || !hasPendingDateFieldChange(input)) return null;
  return saveDateField(input, options);
}

/** 창을 열고, 받은 값으로 그리고, 저장한다. */
import { forgetFocus, holdFocus, keepFocus } from '../lib/focus';
import { DEPART_LABEL, renderDepart, resetDepartArm, setDepartLabel } from './depart';
import { getSheetInstance, q, renderSummary, setError, setLoading, sheetEl, updateBadge } from './parts';
import { request, state } from './requests';
import type { PackingChange, PackingData } from './requests';
import { renderRows } from './rows';

/** 항목 더하기 칸은 여기서 켜고 끈다. 체크 칸 · 누락 신고 · 출발 보고 단추는 그릴 때 `state.canCheck` 를 본다. */
function setCanCheck(el: Element, on: boolean): void {
  state.canCheck = on;
  const addForm = q(el, '[data-foms-packing-add]');
  if (addForm) addForm.classList.toggle('d-none', !on);
}

function applyData(el: HTMLElement, data: PackingData): void {
  setCanCheck(el, !Array.isArray(data.can_check) || data.can_check.length > 0);
  state.items = Array.isArray(data.items) ? data.items : [];
  const total = typeof data.total === 'number' ? data.total : state.items.length;
  const checked = typeof data.checked_count === 'number'
    ? data.checked_count
    : state.items.filter((it) => it.checked).length;
  keepFocus(el, () => {
    renderRows(el, state.items);
    renderSummary(el, checked, total);
    updateBadge(state.trigger, checked, total);
    renderDepart(el, checked, total, data.departed_at, data.departed_by_name);
  });
}

function errorText(error: unknown): string {
  return String((error && (error as Error).message) || error);
}

/** 답을 기다리는 사이 다른 주문을 열었으면 앞 주문의 답은 버린다. */
async function loadPacking(orderId: string): Promise<void> {
  const el = sheetEl();
  if (!el) return;
  setError(el, '');
  setLoading(el, true);
  try {
    const data = await request(orderId, { method: 'GET' });
    if (orderId === state.orderId) applyData(el, data);
  } catch (error) {
    if (orderId === state.orderId) setError(el, errorText(error));
  } finally {
    if (orderId === state.orderId) setLoading(el, false);
  }
}

/** 저장했으면 true. 못 했으면 창에 까닭을 적고 false 를 돌려준다. */
export async function postPacking(change: PackingChange): Promise<boolean> {
  const el = sheetEl();
  if (!el || !state.orderId) return false;
  const orderId = state.orderId;
  setError(el, '');
  try {
    const data = await request(orderId, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
      body: JSON.stringify(change),
    });
    if (orderId === state.orderId) applyData(el, data);
    return true;
  } catch (error) {
    if (orderId === state.orderId) setError(el, errorText(error));
    return false;
  }
}

/** 저장하면 단추를 '보고 완료'로 다시 그리고, 못 하면 다시 누를 수 있게 되돌린다. */
export async function submitDepart(btn: HTMLButtonElement): Promise<void> {
  const el = sheetEl();
  resetDepartArm(btn);
  holdFocus(el, btn);
  btn.disabled = true;
  setDepartLabel(btn, '보고 중...');
  const ok = await postPacking({ departed: true });
  if (ok || !el) return;
  keepFocus(el, () => {
    btn.disabled = false;
    setDepartLabel(btn, DEPART_LABEL);
  });
}

/** 앞 주문의 합계 · 출발 보고 · 쓰는 칸이 남아 보이지 않게 비우고 창을 띄운다. */
function showEmpty(el: Element, orderId: string): void {
  const sub = q(el, '[data-foms-packing-subtitle]');
  if (sub) sub.textContent = '주문 #' + orderId + ' · 제품별 패킹 항목을 체크하세요.';
  const list = q(el, '[data-foms-packing-list]');
  if (list) list.textContent = '';
  setCanCheck(el, false);
  renderSummary(el, 0, 0);
  renderDepart(el, 0, 0, null, null);
  const instance = getSheetInstance(el);
  if (instance) instance.show();
}

export function openSheet(trigger: HTMLElement): void {
  const orderId = trigger.dataset.orderId;
  if (!orderId) return;
  state.orderId = orderId;
  state.date = trigger.dataset.date || '';
  state.trigger = trigger;
  forgetFocus();
  const el = sheetEl();
  if (el) showEmpty(el, orderId);
  void loadPacking(orderId);
}

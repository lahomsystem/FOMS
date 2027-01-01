/** 창을 열고, 받은 값으로 그리고, 저장한다. */
import { forgetFocus, holdFocus, keepFocus } from '../lib/focus';
import { renderDepart, resetDepartArm, setDepartLabel } from './depart';
import { getSheetInstance, q, renderSummary, setError, setLoading, sheetEl, updateBadge } from './parts';
import { apiUrl, isShowing, request, state } from './requests';
import type { PackingChange, PackingData, RowsOf } from './requests';
import { renderRows } from './rows';

/** 항목 더하기 칸은 여기서 켜고 끈다. 체크 칸 · 누락 신고 · 출발 보고 단추는 그릴 때 `state.canCheck` 를 본다. */
function setCanCheck(el: Element, on: boolean): void {
  state.canCheck = on;
  const addForm = q(el, '[data-foms-packing-add]');
  if (addForm) addForm.classList.toggle('d-none', !on);
}

/** 합계와 출발 보고 단추. 아직 받은 것이 없으면 0 으로 그린다. */
function drawCounts(el: Element): void {
  const { checked, total, departedAt, departedByName } = state.counts ?? { checked: 0, total: 0 };
  renderSummary(el, checked, total);
  renderDepart(el, checked, total, departedAt, departedByName);
}

function applyData(el: HTMLElement, data: PackingData, orderId: string): void {
  state.rowsOf = orderId;
  setCanCheck(el, !Array.isArray(data.can_check) || data.can_check.length > 0);
  state.items = Array.isArray(data.items) ? data.items : [];
  const total = typeof data.total === 'number' ? data.total : state.items.length;
  const checked = typeof data.checked_count === 'number'
    ? data.checked_count
    : state.items.filter((it) => it.checked).length;
  state.counts = { checked, total, departedAt: data.departed_at, departedByName: data.departed_by_name };
  keepFocus(el, () => {
    renderRows(el, state.items);
    updateBadge(state.trigger, checked, total);
    drawCounts(el);
  });
}

function errorText(error: unknown): string {
  return String((error && (error as Error).message) || error);
}

/** 답을 기다리는 사이 다른 주문을 열었으면 앞 주문의 답은 버린다. */
async function loadPacking(orderId: string): Promise<void> {
  const el = sheetEl();
  if (!el) return;
  const url = apiUrl(orderId);
  setError(el, '');
  setLoading(el, true);
  try {
    const data = await request(orderId, { method: 'GET' });
    if (isShowing(url)) applyData(el, data, orderId);
  } catch (error) {
    if (isShowing(url)) setError(el, errorText(error));
  } finally {
    if (isShowing(url)) setLoading(el, false);
  }
}

/** 저장했으면 true. 못 했으면 창에 까닭을 적고 false 를 돌려준다. */
export async function postPacking(change: PackingChange): Promise<boolean> {
  const el = sheetEl();
  if (!el || !state.orderId) return false;
  const { orderId, rowsOf } = state;
  const url = apiUrl(orderId);
  const body: PackingChange & RowsOf = { order_id: rowsOf, ...change };
  setError(el, '');
  try {
    const data = await request(orderId, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
      body: JSON.stringify(body),
    });
    if (isShowing(url)) applyData(el, data, orderId);
    return true;
  } catch (error) {
    if (isShowing(url)) setError(el, errorText(error));
    return false;
  }
}

/** 저장하면 단추를 '보고 완료'로 다시 그리고, 못 하면 마지막으로 받은 개수를 보고 되돌린다. */
export async function submitDepart(btn: HTMLButtonElement): Promise<void> {
  const el = sheetEl();
  const { turn } = state;
  resetDepartArm(btn);
  holdFocus(el, btn);
  btn.disabled = true;
  setDepartLabel(btn, '보고 중...');
  const ok = await postPacking({ departed: true });
  // 그사이 다른 주문을 열었으면 이 단추는 새 주문의 것이다.
  if (ok || !el || turn !== state.turn) return;
  keepFocus(el, () => drawCounts(el));
}

/** 앞 주문의 합계 · 출발 보고 · 쓰는 칸이 남아 보이지 않게 비우고 창을 띄운다. */
function showEmpty(el: Element, orderId: string): void {
  const sub = q(el, '[data-foms-packing-subtitle]');
  if (sub) sub.textContent = '주문 #' + orderId + ' · 제품별 패킹 항목을 체크하세요.';
  const list = q(el, '[data-foms-packing-list]');
  if (list) list.textContent = '';
  setCanCheck(el, false);
  drawCounts(el);
  const instance = getSheetInstance(el);
  if (instance) instance.show();
}

/** 적던 항목과 보내는 중이라는 표시는 앞 주문의 것이라 비운다. */
function resetAddForm(el: Element): void {
  const form = q<HTMLFormElement>(el, '[data-foms-packing-add]');
  if (!form) return;
  form.dataset.submitting = '';
  const label = q<HTMLInputElement>(form, '[name="label"]');
  const qty = q<HTMLInputElement>(form, '[name="qty"]');
  const submitBtn = q<HTMLButtonElement>(form, '[type="submit"]');
  if (label) label.value = '';
  if (qty) qty.value = '1';
  if (submitBtn) submitBtn.disabled = false;
}

/** 공장마다 나눈 창이 이 창을 이어 쓴다. 앞 주문의 답이 늦게 와도 그 창의 머리에 적지 않게 한다. */
export function leaveList(): void {
  state.orderId = null;
  state.turn += 1;
}

export function openSheet(trigger: HTMLElement): void {
  const orderId = trigger.dataset.orderId;
  if (!orderId) return;
  const date = trigger.dataset.date || '';
  const el = sheetEl();
  if (orderId !== state.orderId || date !== state.date) {
    state.turn += 1;
    if (el) resetAddForm(el);
  }
  Object.assign(state, { orderId, date, trigger, items: [], rowsOf: null, counts: null });
  forgetFocus();
  if (el) showEmpty(el, orderId);
  void loadPacking(orderId);
}

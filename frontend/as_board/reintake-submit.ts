/** 휴대폰 AS 다시 접수 서랍에 적은 것을 접수하고 사진을 붙인다. */
import { ask } from '../shell/hub';
import type { FinishAnswer, FinishAsk } from './finish-ask';
import { uploader, type UploadRequest, type UploadResult } from './outside';
import { showScreenToast } from './screen-toast';
import { messageOf } from './state';

/** 서랍이 들고 있는 것. 화면을 옮겨도 이어진다. */
export interface ReintakeState {
  orderId: string | null;
  nextCycleNo: number;
  files: File[];
  submitting: boolean;
}

interface Payload {
  as_content: string;
  source_screen: string;
  recurrence?: boolean;
  installer_fault?: boolean;
  as_worker_names?: string[];
  billing_type?: string;
  amount?: number;
  finish_construction?: boolean;
}

interface Registered {
  success?: boolean;
  message?: string;
  reception_log_id?: number | string;
  cycle_no?: number | string;
  is_new_cycle?: boolean;
  main_flow_closed?: boolean;
}

type Upload = (request: Omit<UploadRequest, 'asKind'>) => Promise<UploadResult>;

export const SHEET_ID = 'erp-as-reintake-sheet';

export function inSheet<Found extends HTMLElement = HTMLElement>(selector: string): Found | null {
  return document.getElementById(SHEET_ID)?.querySelector<Found>(selector) ?? null;
}

export function setStatus(message: string, isError = false): void {
  const el = inSheet('[data-as-reintake-status]');
  if (!el) return;
  el.textContent = message || '';
  el.classList.toggle('is-error', isError);
  el.hidden = !message;
}

/** 저장 알림 띠에 띄운다. 띠가 없으면 휴대폰 셸의 알림, 그것도 없으면 경고 창이다. */
function toast(message: string, isError = false): void {
  if (showScreenToast(message, isError, { delay: 2600 })) return;
  const shellToast = ask<(text: string) => void>('fomsShowToast');
  if (shellToast) shellToast(message);
  else window.alert(message);
}

function closeSheet(): void {
  const root = document.getElementById(SHEET_ID);
  const offcanvas = ask<{ Offcanvas?: { getInstance(element: Element): { hide(): void } | null } }>('bootstrap')?.Offcanvas;
  if (root && offcanvas) offcanvas.getInstance(root)?.hide();
}

/** 다시 접수한 뒤 갈 주소. 미완료 탭에서 그 주문을 짚는다. */
function incompleteTabUrl(orderId: string): string {
  const current = new URLSearchParams(window.location.search);
  const params = new URLSearchParams();
  ['sort_dir', 'mine', 'billing', 'q'].forEach((key) => {
    const value = current.get(key);
    if (value) params.set(key, value);
  });
  params.set('tab', 'incomplete');
  params.set('status', 'AS_RECEIVED');
  params.set('focus_order', String(orderId));
  return '/erp/as?' + params.toString();
}

const isChecked = (selector: string): boolean => Boolean(inSheet<HTMLInputElement>(selector)?.checked);

/** 비용을 골랐으면 싣는다. 금액은 유상이고 0보다 클 때만 싣는다. */
function addBilling(payload: Payload): void {
  const type = inSheet('[data-as-reintake-billing].is-on')?.getAttribute('data-as-reintake-billing');
  if (!type) return;
  payload.billing_type = type;
  if (type !== 'paid') return;
  const input = inSheet<HTMLInputElement>('[data-as-reintake-amount]');
  const amount = input ? parseInt(input.value, 10) : NaN;
  if (!isNaN(amount) && amount > 0) payload.amount = amount;
}

function payloadOf(content: string): Payload {
  const payload: Payload = { as_content: content, source_screen: 'erp_as_dashboard_mobile' };
  if (isChecked('[data-as-reintake-recurrence]')) payload.recurrence = true;
  if (isChecked('[data-as-reintake-fault]')) payload.installer_fault = true;
  const names = (inSheet<HTMLInputElement>('[data-as-reintake-worker]')?.value ?? '').split(',')
    .map((name) => name.trim()).filter(Boolean);
  if (names.length) payload.as_worker_names = names;
  addBilling(payload);
  return payload;
}

/** 접수 기록에 사진을 붙인다. 사진만 실패해도 접수는 되돌리지 않는다. 되돌리면 적은 증상이 사라진다. */
async function uploadPhotos(state: ReintakeState, orderId: string, logId?: number | string): Promise<void> {
  if (!state.files.length) return;
  const upload = uploader() as Upload | null;
  if (!upload) {
    toast('사진 업로드 모듈을 불러오지 못했습니다. 접수는 저장됐어요.', true);
    return;
  }
  const files = state.files;
  const result = await upload({
    orderId,
    files,
    folder: 'orders/' + orderId + '/attachments',
    category: 'as',
    asLogId: (logId || null) as string | number,
    sortOrders: files.map((_file, index) => index),
    useDirectUpload: true,
    onUploadProgress: (info) => setStatus('사진·동영상 올리는 중... (' + Math.round(info.done) + '/' + info.total + ')'),
  });
  if (result && result.ok !== result.total) {
    toast('첨부 ' + (result.total - result.ok) + '개 업로드 실패 — 접수는 저장됐어요.', true);
  }
}

/** 접수가 된 뒤의 일. 사진을 붙이고 알린 다음 미완료 탭으로 간다. */
async function finishUp(state: ReintakeState, orderId: string, finish: FinishAnswer, data: Registered): Promise<void> {
  await uploadPhotos(state, orderId, data.reception_log_id);
  closeSheet();
  const cycleNo = parseInt(String(data.cycle_no), 10) || 0;
  toast(data.is_new_cycle && cycleNo > 1
    ? cycleNo + '번째 AS로 접수했어요.'
    : 'AS 접수 내용을 저장했어요.');
  const note = ask<FinishAsk>('FomsAsFinishAsk')?.resultNote(finish, data) ?? '';
  if (note && data.main_flow_closed !== true) window.alert('AS 접수 완료' + note);
  window.location.href = incompleteTabUrl(orderId);
}

async function register(state: ReintakeState, orderId: string, payload: Payload): Promise<void> {
  // 시공일이 지났는데 시공 단계인 주문이면 시공 완료도 같이 할지 먼저 묻는다.
  const asker = ask<FinishAsk>('FomsAsFinishAsk');
  const finish = asker ? await asker.ask(orderId) : 'no';
  if (finish === 'cancel') return;
  if (finish === 'yes') payload.finish_construction = true;
  setStatus('접수하는 중...');
  const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = (await res.json()) as Registered | null;
  if (!data || !data.success) throw new Error((data && data.message) || 'AS 접수에 실패했습니다.');
  await finishUp(state, orderId, finish, data);
}

/** 적은 것을 확인하고 접수한다. 보내는 동안에는 다시 보내지 않는다. */
export async function submitReintake(state: ReintakeState): Promise<void> {
  if (state.submitting || !state.orderId) return;
  const contentEl = inSheet<HTMLTextAreaElement>('[data-as-reintake-content]');
  const content = contentEl ? contentEl.value.trim() : '';
  if (!content) {
    setStatus('이번에 생긴 문제를 적어주세요.', true);
    contentEl?.focus();
    return;
  }
  const payload = payloadOf(content);
  const button = inSheet<HTMLButtonElement>('[data-as-reintake-submit]');
  state.submitting = true;
  if (button) button.disabled = true;
  try {
    await register(state, state.orderId, payload);
  } catch (err) {
    const message = messageOf(err) || '네트워크 오류가 발생했습니다.';
    setStatus(message, true);
    toast(message, true);
  } finally {
    state.submitting = false;
    if (button) button.disabled = false;
  }
}

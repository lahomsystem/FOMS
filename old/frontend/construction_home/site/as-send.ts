/** AS 처리 완료 · 고친 내용 저장 · 완료 취소를 서버에 보낸다. 끝나면 '완료' 탭으로 다시 연다. */
import { plainSave } from '../lib/plain-save';
import { SERVER_ERR, errText, orderIdOf, refresh, showMsg, stateOf, writtenIn } from './as-form';
import type { Photo } from './as-form';
import { nextNumber, sendAsPhotos } from './as-photos';

const MSG_KEY = 'foms-asdone-msg';

function reloadDone(note: string): void {
  try {
    if (note) window.sessionStorage.setItem(MSG_KEY, note);
  } catch (error) {
    console.warn('다시 연 화면에 보일 글을 남기지 못했습니다.', error);
  }
  const url = new URL(window.location.href);
  url.searchParams.set('tab', 'done');
  window.location.replace(url.toString());
}

/** 다시 열기 전에 남겨 둔 글. 한 번 읽으면 지운다. */
export function takeLeftMessage(): string {
  try {
    const note = window.sessionStorage.getItem(MSG_KEY) ?? '';
    window.sessionStorage.removeItem(MSG_KEY);
    return note;
  } catch {
    return '';
  }
}

/** 완료 열쇠. 글이 바뀌면 새로 만든다. */
function doneKey(form: Element, orderId: string, note: string): string {
  const state = stateOf(form);
  if (!state.key || state.keyNote !== note) {
    state.key = `asdone-${orderId}-${Date.now()}-${nextNumber()}`;
    state.keyNote = note;
  }
  return state.key;
}

async function deletePhotos(orderId: string, ids: readonly string[]): Promise<number> {
  let failed = 0;
  for (const id of ids) {
    const url = `/api/orders/${encodeURIComponent(orderId)}/attachments/${encodeURIComponent(id)}`;
    const answer = await plainSave(url, { method: 'DELETE', unreadable: SERVER_ERR });
    if (!answer.success) failed += 1;
  }
  return failed;
}

/** 못 올린 장수를 돌려준다. */
async function uploadNew(orderId: string, logId: string | number, photos: readonly Photo[], startSort: number): Promise<number> {
  if (!photos.length) return 0;
  if (!logId) return photos.length;
  const result = await sendAsPhotos(orderId, photos, { asLogId: logId, sortOrders: photos.map((_photo, i) => startSort + i) });
  return typeof result?.ok === 'number' ? Math.max(0, result.total - result.ok) : photos.length;
}

/** 고칠 때는 글이 그대로여도 먼저 보낸다. 아직 고칠 수 있는 날인지 서버가 가린다. */
export async function sendForm(detail: HTMLElement, form: Element, editing: boolean): Promise<void> {
  const orderId = orderIdOf(detail);
  const note = writtenIn(form);
  const state = stateOf(form);
  if (!orderId || !note || state.busy) return;
  state.busy = true;
  showMsg(detail, '');
  refresh(form);
  const kept = form.querySelectorAll('.fld-asdone__photo[data-asdone-existing]').length;
  const answer = await plainSave(`/api/orders/${encodeURIComponent(orderId)}/as/installer-done`, {
    method: editing ? 'PATCH' : 'POST',
    body: editing ? { note } : { note, idempotency_key: doneKey(form, orderId, note) },
    unreadable: SERVER_ERR,
  });
  if (!answer.success) {
    state.busy = false;
    showMsg(detail, errText(answer));
    refresh(form);
    return;
  }
  const logId = answer.data?.log_id || detail.querySelector('[data-asdone]')?.getAttribute('data-asdone-log') || '';
  const failed = await deletePhotos(orderId, state.removed) + await uploadNew(orderId, logId, state.files, kept);
  reloadDone(failed ? `사진 ${failed}장을 올리지 못했습니다. [고치기]에서 다시 올려 주세요.` : '');
}

export async function cancelDone(detail: HTMLElement): Promise<void> {
  const orderId = orderIdOf(detail);
  if (!orderId) return;
  const url = `/api/orders/${encodeURIComponent(orderId)}/as/installer-done/cancel`;
  const answer = await plainSave(url, { method: 'POST', body: {}, unreadable: SERVER_ERR });
  if (answer.success) {
    reloadDone('');
    return;
  }
  const dialog = detail.querySelector<HTMLElement>('[data-asdone-dialog]');
  if (dialog) dialog.hidden = true;
  const again = dialog?.querySelector<HTMLButtonElement>('[data-asdone-act="cancel-do"]');
  if (again) again.disabled = false;
  showMsg(detail, errText(answer));
}

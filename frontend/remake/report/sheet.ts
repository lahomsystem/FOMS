/** 접수 창을 여닫고 접수를 보낸다. */

import { reasonText } from '../../shell/api';
import { type Answer, post, remakeUrl, settle } from '../lib/server';
import { drawItems, drawNote, type Item, pickedRefs } from './items';
import { clearPhotos, sendPhotos } from './photos';
import { find, nextNumber, sheet, showMessage, state } from './state';

const REFUSED = '접수하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';
const JSON_HEADERS = { 'Content-Type': 'application/json', Accept: 'application/json' };

function reasonOf(answer: Answer<unknown>): string {
  return answer.message || reasonText(answer.error) || REFUSED;
}

function press(name: string, isOn: (value: string | null) => boolean): void {
  document.querySelectorAll(`[data-remake-sheet] [${name}]`).forEach((button) => {
    button.setAttribute('aria-pressed', String(isOn(button.getAttribute(name))));
  });
}

/** 고른 것에 맞춰 단추를 다시 그린다. */
export function refresh(): void {
  const send = find<HTMLButtonElement>('[data-remake-act="submit"]');
  if (send) {
    send.disabled = state.busy || !state.reason || !pickedRefs().length;
    send.textContent = state.busy ? '접수하는 중…' : '재시공 접수';
  }
  press('data-remake-reason', (value) => value === state.reason);
  press('data-remake-rest', (value) => (value === '1') === state.rest);
}

function startOver(orderId: string, opener: HTMLElement): void {
  clearPhotos();
  Object.assign(state, { orderId, reason: '', rest: true, busy: false, key: '', opener });
  const note = find<HTMLTextAreaElement>('[data-remake-note]');
  if (note) note.value = '';
  showMessage('');
  drawNote('장 목록을 불러오는 중입니다.');
}

export async function openSheet(orderId: string | null, opener: HTMLElement): Promise<void> {
  const dim = sheet();
  if (!dim || !orderId) return;
  startOver(orderId, opener);
  dim.hidden = false;
  document.body.classList.add('fld-rm-lock');
  refresh();
  const title = find('.fld-rm-sheet__title');
  title?.setAttribute('tabindex', '-1');
  title?.focus();
  const form = fetch(remakeUrl(orderId, '/form'), { method: 'GET', credentials: 'same-origin', headers: JSON_HEADERS });
  const answer = await settle<{ items?: Item[] }>(form, REFUSED);
  // 답을 기다리는 사이 창을 닫았거나 다른 주문을 열었다.
  if (state.orderId !== orderId) return;
  drawItems((answer.success && answer.data?.items) || []);
  if (answer.success) refresh();
  else showMessage(reasonOf(answer));
}

export function closeSheet(): void {
  const dim = sheet();
  if (!dim || dim.hidden) return;
  dim.hidden = true;
  document.body.classList.remove('fld-rm-lock');
  clearPhotos();
  state.orderId = '';
  state.opener?.focus();
}

function stop(text: string): void {
  state.busy = false;
  showMessage(text);
  refresh();
}

export async function submit(): Promise<void> {
  const { orderId } = state;
  const refs = pickedRefs();
  if (!orderId || state.busy) return;
  if (!refs.length || !state.reason) {
    showMessage(refs.length ? '왜 다시 만드는지 골라 주세요.' : '다시 만들 장을 골라 주세요.');
    return;
  }
  state.busy = true;
  showMessage('');
  refresh();
  const photos = await sendPhotos(orderId);
  if (photos.failed) {
    stop(`사진 ${photos.failed}장을 올리지 못했습니다. 사진을 빼거나 다시 눌러 주세요.`);
    return;
  }
  state.key ||= `remake-${orderId}-${Date.now()}-${nextNumber()}`;
  const answer = await settle(post(remakeUrl(orderId), JSON_HEADERS, {
    item_refs: refs,
    reason: state.reason,
    note: find<HTMLTextAreaElement>('[data-remake-note]')?.value.trim() ?? '',
    photo_ids: photos.ids,
    rest_installed: state.rest,
    idempotency_key: state.key,
  }), REFUSED);
  if (answer.success) window.location.reload();
  else stop(reasonOf(answer));
}

/**
 * 추가AS 가 필요한 집. 이번 AS 를 완료로 남기고, 처리한 사진과 남은 곳 사진을 올린 뒤 남은 일을 새 AS 로 접수한다.
 * 중간에 끊기면 끝난 단계를 기억해 두고, 다시 누르면 남은 단계만 한다.
 */
import { ask } from '../../shell/hub';
import { plainSave } from '../lib/plain-save';
import type { Answer } from '../lib/plain-save';
import { SERVER_ERR, detailOf, errText, orderIdOf, refresh as refreshForm, showMsg, stateOf, textBoxOf, writtenIn } from './as-form';
import { sendAsPhotos } from './as-photos';

const HINT_NEED = '처리 내용과 다시 접수할 AS 내용을 적어 주세요.';
const HINT_OK = '이번 AS는 완료로 남고, 남은 AS는 새로 접수됩니다.';

interface Parts {
  detail: HTMLElement;
  /** 이번에 처리한 것을 적는 칸. */
  made: HTMLElement;
  /** 남은 AS 를 적는 칸. */
  left: HTMLElement;
  done: HTMLButtonElement;
  again: HTMLButtonElement;
  orderId: string;
}

function partsOf(element: Element): Parts | null {
  const detail = detailOf(element);
  const left = detail?.querySelector<HTMLElement>('[data-asdone-form="left"]');
  const made = detail?.querySelector<HTMLElement>('[data-asdone-form="new"]');
  const done = detail?.querySelector<HTMLButtonElement>('[data-asdone-act="submit"]');
  const again = detail?.querySelector<HTMLButtonElement>('[data-asleft-submit]');
  return detail && left && made && done && again ? { detail, left, made, done, again, orderId: orderIdOf(detail) } : null;
}

function refresh({ left, made, again }: Parts): void {
  const ready = Boolean(writtenIn(made) && writtenIn(left));
  const hint = left.querySelector('[data-asleft-hint]');
  if (hint) {
    hint.textContent = ready ? HINT_OK : HINT_NEED;
    hint.classList.toggle('fld-asdone__hint--ok', ready);
  }
  again.disabled = !ready || stateOf(left).busy;
}

function pick(parts: Parts, isLeft: boolean): void {
  const { left, made, done, again } = parts;
  left.hidden = !isLeft;
  again.hidden = !isLeft;
  done.hidden = isLeft;
  const title = made.querySelector('[data-asdone-phototitle]');
  if (title) title.textContent = isLeft ? '조치 뒤 사진' : '완결 사진';
  made.setAttribute('data-asdone-hint-ready', isLeft ? '처리 내용을 적었습니다.' : '완료할 준비가 끝났습니다.');
  refreshForm(made);
  refresh(parts);
}

/** 보내는 동안에는 글 · 사진 · 고르기를 잠근다. 이번 AS 가 완료된 뒤에는 처리 내용과 고르기를 계속 잠가 둔다. */
function lock(parts: Parts, busy: boolean): void {
  const { detail, left, made } = parts;
  const state = stateOf(left);
  const finished = Boolean(state.logId);
  state.busy = busy;
  for (const choice of detail.querySelectorAll<HTMLInputElement>('[data-asleft-pick]')) choice.disabled = busy || finished;
  const [madeText, leftText] = [textBoxOf(made), textBoxOf(left)];
  if (madeText) madeText.readOnly = busy || finished;
  if (leftText) leftText.readOnly = busy;
  for (const form of [made, left]) {
    for (const each of form.querySelectorAll<HTMLInputElement | HTMLButtonElement>('[data-asdone-file], .fld-asdone__x')) each.disabled = busy;
  }
  refresh(parts);
}

/** 아직 안 올라간 사진만 올리고, 올라간 사진은 지우지 못하게 한다. 못 올린 장수를 돌려준다. */
async function upload(form: HTMLElement, orderId: string, logId: string | number | undefined): Promise<number> {
  const all = stateOf(form).files;
  const waiting = all.filter((photo) => !photo.savedId);
  if (!waiting.length) return 0;
  const result = await sendAsPhotos(orderId, waiting, {
    asLogId: logId || null,
    sortOrders: logId ? waiting.map((photo) => all.indexOf(photo)) : null,
  });
  waiting.forEach((photo, i) => {
    const one = result?.results?.[i];
    if (!one?.success || !one.attachment) return;
    photo.savedId = (one.attachment as { id?: unknown }).id;
    form.querySelector(`[data-asdone-new="${photo.id}"] .fld-asdone__x`)?.remove();
  });
  return waiting.filter((photo) => !photo.savedId).length;
}

function goBack(again: HTMLElement, answer: Answer): void {
  const push = answer.channel_push;
  if (push && !push.sent) window.alert(push.message);
  ask<(text: string) => void>('fomsFlashToast')?.('처리한 내용을 올리고 다시 AS 접수했습니다.');
  window.location.assign(again.getAttribute('data-back') ?? '');
}

/** 이번 AS 를 완료로 남긴다. 못 했으면 까닭을 돌려준다. */
async function finishThis({ left, orderId }: Parts, note: string, stamp: string): Promise<string> {
  const state = stateOf(left);
  if (state.logId) return '';
  if (state.doneNote !== note) {
    state.doneKey = `asleft-done-${stamp}`;
    state.doneNote = note;
  }
  const answer = await plainSave(`/api/orders/${encodeURIComponent(orderId)}/as/installer-done`, {
    method: 'POST',
    body: { note, idempotency_key: state.doneKey },
    unreadable: SERVER_ERR,
  });
  if (!answer.success) return errText(answer);
  state.logId = answer.data?.log_id;
  return '';
}

function registerRest({ left, orderId }: Parts, rest: string, stamp: string): Promise<Answer> {
  const state = stateOf(left);
  if (state.restNote !== rest) {
    state.restKey = `asleft-reg-${stamp}`;
    state.restNote = rest;
  }
  return plainSave(`/api/orders/${encodeURIComponent(orderId)}/as/register`, {
    method: 'POST',
    body: {
      as_content: rest,
      source_screen: 'erp_construction_dashboard',
      idempotency_key: state.restKey,
      reception_attachment_ids: state.files.map((photo) => photo.savedId),
    },
    unreadable: SERVER_ERR,
  });
}

async function send(parts: Parts): Promise<void> {
  const { detail, left, made, again, orderId } = parts;
  const state = stateOf(left);
  const [note, rest] = [writtenIn(made), writtenIn(left)];
  if (!note || !rest || state.busy) return;
  const stamp = `${orderId}-${Date.now()}`;
  const stop = (text: string): void => {
    lock(parts, false);
    showMsg(detail, text);
  };
  showMsg(detail, '');
  lock(parts, true);
  const refused = await finishThis(parts, note, stamp);
  if (refused) {
    stop(refused);
    return;
  }
  const failed = await upload(made, orderId, state.logId) + await upload(left, orderId, '');
  if (failed) {
    stop(`처리한 내용은 저장했습니다. 사진 ${failed}장을 올리지 못해 다시 접수는 아직입니다. 아래 단추를 한 번 더 눌러 주세요.`);
    return;
  }
  const answer = await registerRest(parts, rest, stamp);
  if (answer.success) goBack(again, answer);
  else stop(`처리한 내용은 올렸지만 다시 접수하지 못했습니다. 아래 단추를 한 번 더 눌러 주세요. (${errText(answer)})`);
}

/** 글 칸은 `bindAsDone` 이 먼저 듣고 고친 뒤에 여기서 본다. */
export function bindAsLeft(root: HTMLElement): void {
  root.addEventListener('change', (event) => {
    const choice = event.target as HTMLInputElement;
    const parts = choice.matches('[data-asleft-pick]') ? partsOf(choice) : null;
    if (parts) pick(parts, choice.value === 'left' && choice.checked);
  });
  root.addEventListener('input', (event) => {
    const box = event.target as Element;
    const parts = box.matches('[data-asdone-text]') ? partsOf(box) : null;
    if (parts && !parts.left.hidden) refresh(parts);
  });
  root.addEventListener('click', (event) => {
    const button = (event.target as Element).closest('[data-asleft-submit]');
    const parts = button && partsOf(button);
    if (parts) void send(parts);
  });
}

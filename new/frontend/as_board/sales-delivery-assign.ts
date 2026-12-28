/** 영업 택배를 실측 일정에 태우거나 택배로 바꾼다. */
import { buildAsDashboardUrl } from './config';
import { failureText, postJson, succeeded } from './json-answer';
import { closestOf } from './listen';
import { orderIdOf } from './orders';
import { opened, showWindowNote } from './sales-delivery-window';
import { errorText, showFeedback } from './state';

/** 보내는 값과, 서버가 안 된다고 했을 때 · 보내지 못했을 때 보여 줄 글. */
interface Change {
  body: object;
  refused: string;
  broken: (reason: string) => string;
}

/** 배정을 저장한다. 안 되면 까닭을, 되면 빈 글을 준다. */
async function failureOf(orderId: string, { body, refused, broken }: Change): Promise<string> {
  try {
    const answer = await postJson(`/api/orders/${encodeURIComponent(orderId)}/sales-delivery`, body);
    return succeeded(answer) ? '' : failureText(answer, refused);
  } catch (error) {
    return broken(errorText(error));
  }
}

/** 저장이 끝나면 목록을 다시 받아 배지와 요약을 함께 새로 그린다. */
function finish(orderId: string, text: string): void {
  showFeedback(text);
  window.location.href = buildAsDashboardUrl({ focus_order: orderId });
}

/** 줄 안에 지금 어떻게 되고 있는지 적는다. */
function showRowNote(button: Element, text: string, kind: '' | 'ok' | 'error'): void {
  const note = button.closest('.erp-as-sd-cell')?.querySelector('.js-as-sd-msg');
  if (!note) return;
  note.textContent = text;
  note.classList.toggle('is-error', kind === 'error');
  note.classList.toggle('is-ok', kind === 'ok');
}

const ROW_ACTIONS = [
  { hook: '.js-as-sd-unassign', action: 'unassign', done: '배정을 해제했습니다.' },
  { hook: '.js-as-sd-deliver', action: 'deliver', done: '전달 완료로 기록했습니다.' },
  { hook: '.js-as-sd-undeliver', action: 'undeliver', done: '전달 완료를 되돌렸습니다.' },
  { hook: '.js-as-sd-parcel-cancel', action: 'parcel_cancel', done: '택배 전환을 취소했습니다.' },
  { hook: '.js-as-sd-ack', action: 'ack', done: '바뀐 실측일 그대로 유지합니다.' },
];

async function runRowAction(button: HTMLButtonElement, action: string, done: string): Promise<void> {
  const orderId = orderIdOf(button);
  if (!orderId) return;
  button.disabled = true;
  showRowNote(button, '처리 중...', '');
  const failure = await failureOf(orderId, {
    body: { action },
    refused: '전달 배정을 저장하지 못했습니다.',
    broken: (reason) => `전달 배정 저장 실패: ${reason || '네트워크 오류'}`,
  });
  if (failure) {
    button.disabled = false;
    showRowNote(button, failure, 'error');
    showFeedback(failure, true);
    return;
  }
  showRowNote(button, done, 'ok');
  finish(orderId, done);
}

export async function onRowActionClick(e: MouseEvent): Promise<void> {
  for (const { hook, action, done } of ROW_ACTIONS) {
    const button = closestOf<HTMLButtonElement>(e, hook);
    if (!button) continue;
    e.preventDefault();
    e.stopPropagation();
    await runRowAction(button, action, done);
    return;
  }
}

/** 고른 실측 일정에 태운다. 날짜와 담당은 서버가 그 주문에서 다시 읽는다. */
export async function onAssignPick(e: MouseEvent): Promise<void> {
  const button = closestOf<HTMLButtonElement>(e, '.js-as-sd-pick');
  if (!button) return;
  e.preventDefault();
  e.stopPropagation();
  const { orderId, reassign } = opened;
  const note = button.parentElement?.querySelector('.js-as-sd-cand-msg');
  if (note) note.textContent = '';
  button.disabled = true;
  const failure = await failureOf(orderId, {
    body: { action: reassign ? 'reassign' : 'assign', ref_order_id: parseInt(button.dataset.refOrderId ?? '', 10) },
    refused: '배정에 실패했습니다.',
    broken: (reason) => reason || '배정 중 오류가 발생했습니다.',
  });
  if (failure) {
    button.disabled = false;
    if (note) note.textContent = failure;
    showWindowNote(failure, true);
    return;
  }
  finish(orderId, '실측 일정에 전달을 태웠습니다.');
}

const typed = (id: string): string => (document.getElementById(id) as HTMLInputElement | null)?.value.trim() ?? '';

export async function onParcelClick(e: MouseEvent): Promise<void> {
  const button = closestOf<HTMLButtonElement>(e, '.js-as-sd-parcel');
  if (!button) return;
  e.preventDefault();
  e.stopPropagation();
  const { orderId } = opened;
  button.disabled = true;
  showWindowNote('처리 중...', false);
  const failure = await failureOf(orderId, {
    body: { action: 'parcel', carrier: typed('salesDeliveryCarrier'), tracking_no: typed('salesDeliveryTracking') },
    refused: '택배 전환에 실패했습니다.',
    broken: (reason) => `택배 전환 실패: ${reason || '네트워크 오류'}`,
  });
  if (failure) {
    button.disabled = false;
    showWindowNote(failure, true);
    return;
  }
  finish(orderId, '택배로 보내는 것으로 바꿨습니다.');
}

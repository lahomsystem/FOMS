/** PC 의 시공 완료 창. 사진과 코멘트를 받아 끝내고, 나눠 시공하는 주문이면 오늘 끝낸 제품만 끝낸다. */

import { html, NOTHING, setHtml } from '../../shell/html';
import { showModal } from '../../shell/shared-scripts';
import { orderUrl } from '../gate/save';
import {
  extendVisitBody, isStaleVisit, leavesRemaining, mountVisitItems, notifyVisit, TOAST_WAIT_MS, visitBlocked, visitButtonLabel,
} from '../gate/visit-items';
import { postOrOverride } from './override';
import type { Answer } from './override';
import { chosenFiles, closeForm, formOf, resetForm, showDone, showError, uploadChosen } from './upload';
import type { WorkForm } from './upload';

const HOME_URL = '/erp/construction/dashboard';
const BUTTON_LABEL = html`<i class="fas fa-check"></i> 완료 처리`;
const LEAD_KEEP = '오늘 끝낸 제품만 시공 끝으로 남기고, 주문은 지금 단계에 그대로 남아요.';
/** 서버는 모자란 증빙을 번호로만 알려 준다. */
const MISSING_WORDS = new Map([['after', '완료 사진 2장'], ['signature', '고객 서명']]);

function missingText(answer: Answer): string {
  const missing = (answer.data as { missing?: unknown } | null | undefined)?.missing;
  if (!Array.isArray(missing) || !missing.length) return '';
  return `${missing.map((key) => MISSING_WORDS.get(key) ?? String(key)).join(', ')}이 필요합니다`;
}

/** 남은 시공 한 줄. 서버가 목록의 줄이나 카드에 실어 준 글이다. */
function remainingNote(orderId: string): string {
  const row = document.querySelector(`[data-remaining-construction][data-order-id="${orderId}"]`);
  return row?.getAttribute('data-remaining-construction') ?? '';
}

/** 고른 제품에 맞춰 단추와 머리 글을 바꾼다. 보내는 중이면 늦게 온 목록이 단추를 다시 켜지 않게 한다. */
function refreshButton(modal: HTMLElement): void {
  const button = formOf('complete')?.button;
  if (!button) return;
  const label = visitButtonLabel(modal, '');
  if (label) button.textContent = label;
  else setHtml(button, BUTTON_LABEL);
  button.disabled = button.hasAttribute('data-busy') || visitBlocked(modal);
  const lead = modal.querySelector<HTMLElement>('[data-cons-complete-lead]');
  if (!lead) return;
  const first = lead.dataset.leadText ?? lead.textContent ?? '';
  lead.dataset.leadText = first;
  lead.textContent = leavesRemaining(modal) ? LEAD_KEEP : first;
}

function releaseButton(): void {
  const form = formOf('complete');
  if (!form) return;
  form.button.removeAttribute('data-busy');
  refreshButton(form.modal);
}

function mountItems(modal: HTMLElement, orderId: string): void {
  void mountVisitItems(
    modal,
    () => document.getElementById('erp-cons-complete-remaining'),
    orderId,
    () => formOf('complete')?.orderId.value === orderId,
    () => refreshButton(modal),
  );
}

export function openComplete(orderId: string): void {
  const form = resetForm('complete', orderId);
  if (!form) return;
  form.input.value = '';
  const note = form.modal.querySelector('#erp-cons-complete-remaining');
  if (note) {
    note.textContent = remainingNote(orderId);
    note.classList.toggle('d-none', !note.textContent);
  }
  mountItems(form.modal, orderId);
  showModal(form.modal);
}

/** 사진을 골랐으면 먼저 올린다. 다 올라가지 않았으면 false 이고, 주문은 끝내지 않는다. */
async function sendPhotos(form: WorkForm, orderId: string): Promise<boolean> {
  const files = chosenFiles(form);
  if (!files.length) {
    form.status.textContent = '사진 업로드 없이 상태 변경 중...';
    return true;
  }
  const { ok, total } = await uploadChosen(form, orderId, files, 'construction');
  if (ok < total) {
    showError(form, '일부 파일 업로드에 실패했습니다. 다시 시도해주세요.');
    return false;
  }
  showDone(form, `${ok}개 사진 업로드 완료! 상태 변경 중...`);
  return true;
}

/** 올리는 사이에 고친 코멘트와 제품도 들어가게, 사진이 다 올라간 뒤에 읽는다. */
function completeBody(orderId: string): Record<string, unknown> {
  const modal = formOf('complete')?.modal;
  const note = modal?.querySelector<HTMLTextAreaElement>('#erp-cons-complete-note')?.value ?? '';
  const body = { completion_note: note.trim() };
  return modal ? extendVisitBody(modal, orderId, body) : body;
}

function goHome(): void {
  window.location.href = HOME_URL;
}

/** 일부만 끝냈으면 알림을 읽을 시간을 두고 화면을 새로 연다. */
function finish(answer: Answer): void {
  closeForm('complete');
  if (notifyVisit(answer.data)) setTimeout(goHome, TOAST_WAIT_MS);
  else goHome();
}

/** 예전 화면이 까닭 글의 ` 와 $ 앞에 붙이던 빗금을 그대로 둔다. */
function marked(text: string): string {
  return text.replace(/[`$]/g, '\\$&');
}

/** 증빙이 모자라 막혔으면 무엇이 모자란지 적고, 바로 채울 수 있게 완료 준비 창을 여는 단추를 둔다. */
function showRefusal({ status }: WorkForm, orderId: string, answer: Answer): void {
  const missing = missingText(answer);
  const reason = String(answer.message || answer.error || '완료 처리에 실패했습니다.');
  const text = marked(missing ? `${reason} — ${missing}` : reason);
  const open = html` <button type="button" class="btn btn-sm btn-link erp-construction-action" data-order-id="${orderId}" data-action="openCompleteGate">완료 준비 열기</button>`;
  setHtml(status, html`<span class="text-danger">오류: ${text}</span>${missing ? open : NOTHING}`);
}

function refuse(form: WorkForm, orderId: string, answer: Answer): void {
  if (answer.left_as_is) setHtml(form.status, NOTHING);
  else showRefusal(form, orderId, answer);
  releaseButton();
  const modal = isStaleVisit(answer) && formOf('complete')?.modal;
  if (modal) mountItems(modal, orderId);
}

export async function submitComplete(): Promise<void> {
  const form = formOf('complete');
  const orderId = form?.orderId.value;
  if (!form || !orderId) return;
  form.button.disabled = true;
  form.button.setAttribute('data-busy', '1');
  if (!await sendPhotos(form, orderId)) {
    releaseButton();
    return;
  }
  const body = completeBody(orderId);
  try {
    const answer = await postOrOverride(orderUrl(orderId, 'construction/complete'), body, (refusal) => (missingText(refusal) ? 'EVIDENCE_MISSING' : ''));
    if (answer.success) finish(answer);
    else refuse(form, orderId, answer);
  } catch (error) {
    console.error('시공 완료를 보내지 못했습니다.', error);
    showError(form, '처리 중 오류가 발생했습니다.');
    releaseButton();
  }
}

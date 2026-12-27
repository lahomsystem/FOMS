/** AS 접수 창. 사진과 내용을 받아 AS 를 접수한다. 이미 접수한 AS 면 접수 사진을 새 사진으로 바꾼다. */

import { prepPhotoInput } from '../../shell/bridges/photos';
import type { UploadResult } from '../../shell/bridges/photos';
import { ask } from '../../shell/hub';
import { showModal } from '../../shell/shared-scripts';
import { orderUrl } from '../gate/save';
import { postJson } from './override';
import type { Answer } from './override';
import { chosenFiles, closeForm, formOf, listOldPhotoIds, removeOldPhotos, resetForm, showDone, showError, uploadChosen } from './upload';
import type { WorkForm } from './upload';

const REUPLOAD_NOTE = '이번 AS를 접수할 때 올린 사진이 새 사진으로 바뀝니다. 완결 사진과 AS 도면은 그대로 남습니다. AS 내용을 비워 두면 처음 적은 내용과 접수일도 그대로입니다.';

type Finish = 'yes' | 'no' | 'cancel';

/** 시공이 안 끝난 주문이면 시공 완료도 같이 할지 묻는 공용 창. */
interface FinishScript {
  ask(orderId: string, host: HTMLElement): Promise<Finish>;
  resultNote(finish: Finish, answer: AsAnswer): string;
}

interface AsAnswer extends Answer {
  /** 카카오 채널로도 알렸는지. */
  channel_push?: { sent?: boolean; message?: string } | null;
  /** 시공 완료까지 함께 끝냈는지. */
  main_flow_closed?: boolean;
}

function modeInput({ modal }: WorkForm): HTMLInputElement | null {
  return modal.querySelector('#erp-cons-as-reupload-mode');
}

function contentInput({ modal }: WorkForm): HTMLTextAreaElement | null {
  return modal.querySelector('#erp-cons-as-content');
}

function openAs(orderId: string, mode: '0' | '1', note: string): void {
  const form = resetForm('as', orderId);
  if (!form) return;
  const modeBox = modeInput(form);
  if (modeBox) modeBox.value = mode;
  const content = contentInput(form);
  if (content) content.value = '';
  prepPhotoInput(form.input);
  form.status.textContent = note;
  showModal(form.modal);
}

export function openAsAcceptModal(orderId: string): void {
  openAs(orderId, '0', '');
}

export function openAsReuploadModal(orderId: string): void {
  openAs(orderId, '1', REUPLOAD_NOTE);
}

function signedIn(): boolean {
  const id = document.getElementById('erp-dashboard-config')?.getAttribute('data-current-user-id');
  return Boolean(parseInt(id ?? '', 10));
}

/** 접수하면 서버가 AS방에 사진을 바로 보내므로 예전 사진은 접수보다 먼저 지운다. 다 올라가지 않았으면 null 이다. */
async function sendPhotos(form: WorkForm, orderId: string, files: File[]): Promise<UploadResult | null> {
  const isReupload = modeInput(form)?.value === '1';
  const oldIds = isReupload && signedIn() ? await listOldPhotoIds(orderId, 'as', (photo) => photo.is_as_reception === true) : [];
  const result = await uploadChosen(form, orderId, files, 'as');
  if (result.ok < result.total) {
    showError(form, `일부 사진을 올리지 못했습니다. ${isReupload ? '예전 사진은 그대로 있습니다. ' : ''}다시 시도해 주세요.`);
    return null;
  }
  await removeOldPhotos(orderId, oldIds);
  return result;
}

function photoIds({ results }: UploadResult): unknown[] {
  return (results ?? []).map((each) => (each?.attachment as { id?: unknown } | null | undefined)?.id).filter(Boolean);
}

async function register(form: WorkForm, orderId: string, finish: Finish, photos: UploadResult): Promise<AsAnswer> {
  form.status.textContent = 'AS 접수 등록 중...';
  const current = formOf('as');
  const response = await postJson(orderUrl(orderId, 'as/register'), {
    as_content: (current && contentInput(current)?.value.trim()) ?? '',
    source_screen: 'erp_construction_dashboard',
    finish_construction: finish === 'yes' || undefined,
    reception_attachment_ids: photoIds(photos),
  });
  return await response.json() as AsAnswer;
}

/** 접수는 됐지만 카카오 채널에 못 알렸거나 시공 완료를 못 했으면 알린다. */
function warnLeftovers(finish: Finish, answer: AsAnswer): void {
  const push = answer.channel_push;
  if (push && !push.sent) window.alert(push.message);
  if (finish === 'yes' && answer.main_flow_closed !== true) {
    window.alert(`AS 접수 완료${ask<FinishScript>('FomsAsFinishAsk')?.resultNote(finish, answer) ?? ''}`);
  }
}

/** 접수까지 끝났으면 true. 아니면 창에 까닭이 적혀 있다. */
async function accept(form: WorkForm, orderId: string, files: File[], finish: Finish): Promise<boolean> {
  const photos = await sendPhotos(form, orderId, files);
  if (!photos) return false;
  const answer = await register(form, orderId, finish, photos);
  if (!answer.success) {
    showError(form, `접수 등록 실패: ${String(answer.message || '알 수 없음')}`);
    return false;
  }
  showDone(form, 'AS 접수 등록 완료. (접수일·상태 반영)');
  warnLeftovers(finish, answer);
  return true;
}

export async function submitAsAccept(): Promise<void> {
  const form = formOf('as');
  const orderId = form?.orderId.value;
  if (!form || !orderId) return;
  const files = chosenFiles(form);
  if (!files.length) {
    showError(form, 'AS 사진을 선택해주세요.');
    return;
  }
  form.button.disabled = true;
  const finish = await ask<FinishScript>('FomsAsFinishAsk')?.ask(orderId, form.modal) ?? 'no';
  if (finish === 'cancel') {
    form.button.disabled = false;
    return;
  }
  try {
    if (await accept(form, orderId, files, finish)) {
      closeForm('as');
      window.location.reload();
    } else {
      form.button.disabled = false;
    }
  } catch (error) {
    console.error('AS 접수를 보내지 못했습니다.', error);
    showError(form, '처리 중 오류가 발생했습니다.');
    form.button.disabled = false;
  }
}

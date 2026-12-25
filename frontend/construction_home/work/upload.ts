/** 사진을 올리는 PC 창 셋(시공 완료 · 다시 올리기 · AS 접수)의 칸, 사진 올리기, 예전 사진 지우기. */

import { uploadPhotos } from '../../shell/bridges/photos';
import type { UploadResult } from '../../shell/bridges/photos';
import { html, setHtml } from '../../shell/html';
import { hideModal } from '../../shell/shared-scripts';
import { orderUrl } from '../gate/save';

const MODAL_IDS = { complete: 'erpConstructionCompleteModal', reupload: 'erpConstructionReuploadModal', as: 'erpConstructionAsAcceptModal' };

export type FormKind = keyof typeof MODAL_IDS;

export interface WorkForm {
  modal: HTMLElement;
  /** 창을 연 주문의 번호가 적힌 숨은 칸. */
  orderId: HTMLInputElement;
  input: HTMLInputElement;
  status: HTMLElement;
  progress: HTMLElement;
  bar: HTMLElement;
  button: HTMLButtonElement;
}

interface Photo {
  id?: number | string;
  can_delete?: boolean;
  is_signature?: boolean;
  /** 이번 AS 를 접수할 때 올린 사진. */
  is_as_reception?: boolean;
}

/** 지금 화면에 있는 창의 칸. 시공 화면을 떠났으면 null 이다. */
export function formOf(kind: FormKind): WorkForm | null {
  const modal = document.getElementById(MODAL_IDS[kind]);
  if (!modal) return null;
  const part = <T extends HTMLElement>(name: string): T => modal.querySelector(`#erp-cons-${kind}-${name}`) as T;
  return {
    modal,
    orderId: part('order-id'),
    input: part('input'),
    status: part('status'),
    progress: part('progress'),
    bar: part('progress-bar'),
    button: part('btn'),
  };
}

/** 창을 이 주문의 것으로 바꾸고, 지난번에 남은 글과 진행 막대를 치운다. */
export function resetForm(kind: FormKind, orderId: string): WorkForm | null {
  const form = formOf(kind);
  if (!form) return null;
  form.orderId.value = orderId;
  form.status.textContent = '';
  form.progress.classList.add('d-none');
  return form;
}

export function closeForm(kind: FormKind): void {
  const form = formOf(kind);
  if (form) hideModal(form.modal);
}

export function showError({ status }: WorkForm, text: string): void {
  setHtml(status, html`<span class="text-danger">${text}</span>`);
}

export function showDone({ status }: WorkForm, text: string): void {
  setHtml(status, html`<span class="text-success">${text}</span>`);
}

export function chosenFiles({ input }: WorkForm): File[] {
  return Array.from(input.files ?? []);
}

function directUploadOn(): boolean {
  return document.getElementById('foms-construction-config')?.getAttribute('data-foms-direct-upload') === 'true';
}

function setBar(bar: HTMLElement, percent: number): void {
  bar.style.setProperty('--foms-cons-progress', `${percent}%`);
  bar.textContent = `${percent}%`;
}

/** 고른 사진을 올리며 몇 장째인지 창에 적는다. 올리는 스크립트가 실리지 않았으면 던진다. */
export async function uploadChosen(form: WorkForm, orderId: string, files: File[], category: 'construction' | 'as'): Promise<UploadResult> {
  const { status, bar } = form;
  status.textContent = `이미지 최적화 중... (0/${files.length})`;
  form.progress.classList.remove('d-none');
  setBar(bar, 0);
  const result = await uploadPhotos({
    orderId,
    files,
    folder: `orders/${orderId}/attachments`,
    category,
    useDirectUpload: directUploadOn(),
    onPrepareProgress: ({ done, total }) => { status.textContent = `이미지 최적화 중... (${done}/${total})`; },
    onUploadProgress: ({ done, total }) => {
      setBar(bar, Math.round((done / files.length) * 100));
      status.textContent = `업로드 중... (${Math.round(done)}/${total})`;
    },
  });
  if (!result) throw new Error('사진을 올리는 스크립트가 실리지 않았습니다.');
  return result;
}

/** 새 사진으로 바꿀 예전 사진의 번호. 올리기 전에 읽는다. 읽지 못하면 아무것도 바꾸지 않게 던진다. */
export async function listOldPhotoIds(orderId: string, category: 'construction' | 'as', isOld: (photo: Photo) => boolean): Promise<(number | string)[]> {
  const response = await fetch(orderUrl(orderId, `attachments?category=${category}`));
  const answer = await response.json() as { success?: boolean; message?: string; attachments?: (Photo | null)[] };
  if (!answer.success) throw new Error(answer.message || '사진 목록을 읽지 못했습니다.');
  return (answer.attachments ?? []).flatMap((photo) => (photo?.id && photo.can_delete === true && isOld(photo) ? [photo.id] : []));
}

async function removePhoto(orderId: string, id: number | string): Promise<boolean> {
  try {
    return (await fetch(orderUrl(orderId, `attachments/${id}`), { method: 'DELETE' })).ok;
  } catch {
    return false;
  }
}

/** 새 사진이 다 올라간 뒤에만 부른다. 올리다 끊겨도 예전 사진이 남아야 한다. 못 지운 사진이 있으면 알린다. */
export async function removeOldPhotos(orderId: string, ids: (number | string)[]): Promise<void> {
  const removed = await Promise.all(ids.map((id) => removePhoto(orderId, id)));
  const left = removed.filter((ok) => !ok).length;
  if (left) window.alert(`새 사진은 올라갔지만 예전 사진 ${left}장을 지우지 못했습니다. 첨부에서 직접 지워 주세요.`);
}

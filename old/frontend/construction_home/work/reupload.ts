/** 시공 사진 다시 올리기 창. 새 사진이 다 올라간 뒤에만 예전 시공 사진을 지운다. */

import { prepPhotoInput } from '../../shell/bridges/photos';
import { showModal } from '../../shell/shared-scripts';
import { chosenFiles, closeForm, formOf, listOldPhotoIds, removeOldPhotos, resetForm, showDone, showError, uploadChosen } from './upload';
import type { WorkForm } from './upload';

/** 파일 이름이 보이지 않는 칸이라 고른 장수를 카메라 단추 옆에 적는다. */
export function paintCount(): void {
  const form = formOf('reupload');
  const count = form?.modal.querySelector('#erp-cons-reupload-count');
  if (!form || !count) return;
  const chosen = chosenFiles(form).length;
  count.textContent = chosen ? `${chosen}장을 골랐습니다.` : '여러 장을 한 번에 고를 수 있습니다.';
}

export function openReupload(orderId: string): void {
  const form = resetForm('reupload', orderId);
  if (!form) return;
  prepPhotoInput(form.input);
  paintCount();
  showModal(form.modal);
}

/** 다 바꿨으면 true. 새 사진이 하나라도 못 올라가면 예전 사진을 그대로 둔다. */
async function swapPhotos(form: WorkForm, orderId: string, files: File[]): Promise<boolean> {
  const oldIds = await listOldPhotoIds(orderId, 'construction', (photo) => !photo.is_signature);
  const { ok, total } = await uploadChosen(form, orderId, files, 'construction');
  if (ok < total) {
    showError(form, '일부 사진을 올리지 못했습니다. 예전 사진은 그대로 있습니다. 다시 시도해 주세요.');
    return false;
  }
  form.status.textContent = '예전 사진을 지우는 중...';
  await removeOldPhotos(orderId, oldIds);
  showDone(form, `새 사진 ${ok}장을 올렸습니다.`);
  return true;
}

export async function submitReupload(): Promise<void> {
  const form = formOf('reupload');
  const orderId = form?.orderId.value;
  if (!form || !orderId) return;
  const files = chosenFiles(form);
  if (!files.length) {
    showError(form, '새 사진을 선택해주세요.');
    return;
  }
  form.button.disabled = true;
  try {
    if (await swapPhotos(form, orderId, files)) {
      closeForm('reupload');
      window.location.reload();
    } else {
      form.button.disabled = false;
    }
  } catch (error) {
    console.error('시공 사진을 다시 올리지 못했습니다.', error);
    showError(form, '처리 중 오류가 발생했습니다.');
    form.button.disabled = false;
  }
}

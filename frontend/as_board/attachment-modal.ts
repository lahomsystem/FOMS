/** 주문의 사진 창을 열고, 사진을 올리고, AS방에 보낸다. */
import { html, setHtml } from '../shell/html';

import { modalOrderId, refreshAttachments, setModalOrder } from './attachments';
import { closestOf } from './listen';
import { orderIdOf } from './orders';
import { anchorMaker, asKindOf, newModal, pushConfirm, uploader, type UploadResult } from './outside';
import { errorText, messageOf, showFeedback } from './state';
import { addWaitingCards, markDone } from './upload-cards';

const LOADING = html`<div class="col-12 text-center py-4">
  <div class="spinner-border text-primary" role="status"></div>
  <p class="mt-2 mb-0 text-muted small">불러오는 중...</p></div>`;

const byId = (id: string) => document.getElementById(id);
const galleryBox = () => byId('erp-attachments-category-gallery');
const uploadButton = () => byId('as-modal-upload-btn') as HTMLButtonElement | null;

function setDisabled(button: HTMLButtonElement | null, disabled: boolean): void {
  if (button) button.disabled = disabled;
}

export async function onPhotosClick(e: MouseEvent): Promise<void> {
  const orderId = orderIdOf(closestOf(e, '.as-photos-btn'));
  if (!orderId) return;
  setModalOrder(orderId);
  const modal = byId('asErpAttachmentsCategoryModal');
  const tabs = byId('erp-attachments-category-tabs');
  const gallery = galleryBox();
  if (!modal || !tabs || !gallery) return;
  tabs.innerHTML = '';
  setHtml(gallery, LOADING);
  newModal(modal).show();
  await refreshAttachments();
}

/** 보낼 글은 서버가 저장된 주문으로 만든다. 여기서는 확인 창을 띄우고 결과만 알린다. */
export async function onChannelPush(): Promise<void> {
  if (!modalOrderId) return;
  const confirmAndSend = pushConfirm();
  if (!confirmAndSend) {
    showFeedback('AS 전송 확인창을 불러오지 못했습니다.', true);
    return;
  }
  const button = byId('as-modal-channel-push-btn') as HTMLButtonElement | null;
  setDisabled(button, true);
  try {
    const result = await confirmAndSend({ orderId: modalOrderId });
    if (!result || result.cancelled) return;
    if (result.success) showFeedback(`AS방으로 전송했습니다. (첨부 ${result.files_count || 0}건)`);
    else showFeedback(`전송 실패: ${result.error || result.message || '알 수 없는 오류'}`, true);
  } catch (error) {
    showFeedback(`네트워크 오류: ${errorText(error)}`, true);
  } finally {
    setDisabled(button, false);
  }
}

export function onUploadClick(): void {
  const input = byId('as-modal-upload-input') as HTMLInputElement | null;
  if (!modalOrderId || !input) return;
  input.value = '';
  input.click();
}

type ShowProgress = (text: string, hideAfter?: number) => void;

/**
 * 올리기 단추 옆에 지금 어떻게 되고 있는지 적는 함수를 만든다. `hideAfter` 가 있으면 그만큼 뒤에 감춘다.
 * 올리는 동안 화면을 옮겨도 새 화면에 적지 않도록, 올리기 시작한 화면의 자리를 붙들어 둔다.
 */
function progressWriter(): ShowProgress {
  const box = byId('as-modal-upload-status');
  return (text, hideAfter) => {
    if (!box) return;
    box.style.display = 'block';
    box.textContent = text;
    if (hideAfter) setTimeout(() => { box.style.display = 'none'; }, hideAfter);
  };
}

async function upload(orderId: string, files: File[], anchor: { asLogId: string | number; nextSort: number }, showProgress: ShowProgress): Promise<UploadResult> {
  const cards = addWaitingCards(galleryBox(), files);
  showProgress(`업로드 중... (0/${files.length})`);
  const uploadAll = uploader();
  if (!uploadAll) throw new Error('AS 사진 업로드 중 오류가 발생했습니다.');
  return uploadAll({
    orderId,
    files,
    folder: `orders/${orderId}/attachments`,
    category: 'as',
    asLogId: anchor.asLogId,
    asKind: asKindOf(uploadButton()),
    sortOrders: files.map((_file, index) => anchor.nextSort + index),
    useDirectUpload: true,
    onPrepareProgress: ({ done, total }) => showProgress(`이미지 최적화 중... (${done}/${total})`),
    onUploadProgress: ({ done, total }) => showProgress(`업로드 중... (${Math.round(done)}/${total})`),
    onFileDone: (done) => markDone(cards, done),
  });
}

async function showUploaded(ok: number, total: number, showProgress: ShowProgress): Promise<void> {
  showProgress(ok === total ? '업로드 완료.' : `업로드 완료 (${ok}/${total}).`, 2000);
  if (ok <= 0) {
    showFeedback('AS 사진 업로드에 실패했습니다.', true);
    return;
  }
  await refreshAttachments();
  showFeedback(`AS 사진 ${ok}개가 추가되었습니다.`);
}

export async function onUploadChange(e: Event): Promise<void> {
  const input = e.currentTarget as HTMLInputElement;
  const orderId = modalOrderId;
  const files = Array.from(input.files ?? []);
  input.value = '';
  if (!orderId || !files.length) return;
  const button = uploadButton();
  const showProgress = progressWriter();
  setDisabled(button, true);
  try {
    const makeAnchor = anchorMaker();
    if (!makeAnchor) {
      showFeedback('AS 첨부 위치를 준비하지 못했습니다.', true);
      return;
    }
    const { ok } = await upload(orderId, files, await makeAnchor(orderId), showProgress);
    await showUploaded(ok, files.length, showProgress);
  } catch (error) {
    console.error(error);
    showProgress('업로드 중 오류가 발생했습니다.', 2500);
    showFeedback(messageOf(error) || 'AS 사진 업로드 중 오류가 발생했습니다.', true);
  } finally {
    setDisabled(button, false);
  }
}

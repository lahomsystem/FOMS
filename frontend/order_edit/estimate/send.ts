/** 견적서 그림을 채널톡에 보내거나 파일로 저장한다. */
import { reasonText } from '../../shell/api';
import {
  erpHasPriorChannelPush,
  erpIsChannelPushResendNoteRequired,
  erpMarkChannelPushSent,
  erpPromptChannelPushResendNote,
} from '../panels/push-confirm';
import { erpCanUsePersistedOrderAction, erpFollowRecordVersion, erpIsDraftBackedOrder } from '../shared/order-id';
import { captureEstimateDataUrl } from './capture';
import { type EstimateView, errorText, openEstimatePreviewModal, showOriginalInstead } from './mobile-preview';
import { canShareEstimateFile, getOrderId, isIosLike } from './words';

interface PushAnswer {
  success?: boolean;
  error?: unknown;
  message?: unknown;
  base_mutation_version?: number | null;
  mutation_version?: number | null;
}

/** 브라우저가 그림을 다 읽을 때까지 잠깐 두었다가 주소를 버린다. */
function revokeSoon(url: string): void {
  if (url.startsWith('blob:')) window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function captureEstimateBlob(): Promise<{ blob: Blob; url: string } | null> {
  const url = await captureEstimateDataUrl({ preferBlobUrl: true });
  if (!url) return null;
  try {
    const response = await fetch(url);
    return { blob: await response.blob(), url };
  } catch (err) {
    if (url.startsWith('blob:')) URL.revokeObjectURL(url);
    throw err;
  }
}

/** 저장하지 않은 주문을 보내면 채널톡의 그림이 저장된 내용과 달라진다. */
function canPush(orderId: number): boolean {
  if (!orderId || erpIsDraftBackedOrder()) {
    erpCanUsePersistedOrderAction('견적서 전송은');
    return false;
  }
  if (document.getElementById('est-document')) return true;
  alert('견적서가 로드되지 않았습니다.');
  return false;
}

async function postEstimate(orderId: number, image: Blob, changeNote: string | null): Promise<PushAnswer> {
  const form = new FormData();
  form.append('order_id', String(orderId));
  form.append('image', image, 'estimate.png');
  if (changeNote) form.append('change_note', changeNote);
  const response = await fetch('/api/channel/push-estimate', { method: 'POST', body: form });
  return await response.json() as PushAnswer;
}

function showSent(btn: HTMLButtonElement, restore: () => void): void {
  btn.innerHTML = '<i class="fas fa-check"></i> 전송완료';
  btn.classList.replace('erp-pro-btn--primary', 'erp-pro-btn--success');
  window.setTimeout(() => {
    btn.classList.replace('erp-pro-btn--success', 'erp-pro-btn--primary');
    restore();
  }, 3000);
}

/**
 * 견적서 그림을 채널톡 견적서 방에 보낸다. 전에 보낸 적이 있으면 무엇이 바뀌었는지 적어야 보낸다.
 * 다른 사람이 먼저 보낸 것을 이 화면이 모르면 서버가 거절한다. 그때 바뀐 내용을 묻고 한 번만 다시 보낸다.
 */
async function pushEstimate(btn: HTMLButtonElement, retryNote: string | null = null): Promise<void> {
  const orderId = getOrderId();
  if (!canPush(orderId)) return;

  let changeNote = retryNote;
  if (!changeNote && erpHasPriorChannelPush('estimate')) {
    changeNote = await erpPromptChannelPushResendNote('estimate');
    if (!changeNote) return;
  }

  const originalHtml = btn.innerHTML;
  const restore = (): void => {
    btn.innerHTML = originalHtml;
    btn.disabled = false;
  };
  btn.disabled = true;
  btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 전송중...';

  let captured: Awaited<ReturnType<typeof captureEstimateBlob>> = null;
  try {
    captured = await captureEstimateBlob();
    if (!captured?.blob.size) throw new Error('견적서 이미지 생성 실패');
    const answer = await postEstimate(orderId, captured.blob, changeNote);
    if (answer.success) {
      erpFollowRecordVersion(orderId, answer);
      erpMarkChannelPushSent('estimate', new Date().toISOString());
      showSent(btn, restore);
      return;
    }
    const reason = reasonText(answer.error) || reasonText(answer.message) || '알 수 없는 오류';
    if (!retryNote && erpIsChannelPushResendNoteRequired(reason)) {
      erpMarkChannelPushSent('estimate');
      restore();
      const note = await erpPromptChannelPushResendNote('estimate');
      if (note) void pushEstimate(btn, note);
      return;
    }
    alert(`채널톡 전송 실패:\n${reason}`);
    restore();
  } catch (err) {
    console.error('[estimate-preview] 견적서 채널톡 전송 실패:', err);
    alert(`견적서 전송 중 오류가 발생했습니다.\n${errorText(err)}`);
    restore();
  } finally {
    if (captured) revokeSoon(captured.url);
  }
}

export function bindChannelPushButton(): void {
  const btn = document.querySelector<HTMLButtonElement>('#btn-est-channel-push');
  if (!btn || btn.dataset.chPushBound === '1') return;
  btn.dataset.chPushBound = '1';
  btn.addEventListener('click', () => { void pushEstimate(btn); });
}

function download(url: string, filename: string): void {
  const link = document.createElement('a');
  link.download = filename;
  link.href = url;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  revokeSoon(url);
}

/**
 * 견적서를 그림 파일로 저장한다. 아이폰은 그림 파일을 바로 내려받지 못해 창에 띄운다.
 * 띄운 그림을 길게 눌러도 사진 앱에 들어가지 않는 때가 있어, 창의 [사진에 저장]으로 공유 창을 열게 한다.
 */
async function saveEstimateImage(view: EstimateView): Promise<void> {
  const number = document.getElementById('est-estimate-number')?.textContent?.trim();
  const filename = `${number || '견적서'}.png`;
  const onPhone = isIosLike();
  const url = await captureEstimateDataUrl({ preferBlobUrl: !onPhone });
  if (!url) throw new Error('이미지 생성 실패');
  if (!onPhone) {
    download(url, filename);
    return;
  }
  openEstimatePreviewModal(view, {
    dataUrl: url,
    filename,
    hint: canShareEstimateFile()
      ? "아래 '사진에 저장' 을 누르면 공유 시트에서 사진 보관함에 저장됩니다."
      : "이미지를 길게 눌러 '사진에 저장'을 선택하세요.",
  });
}

async function exportEstimate(view: EstimateView, btn: HTMLButtonElement): Promise<void> {
  if (!document.getElementById('est-document')) {
    alert('견적서가 로드되지 않았습니다.');
    return;
  }

  const originalHTML = btn.innerHTML;
  btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 저장 중...';
  btn.disabled = true;
  try {
    await saveEstimateImage(view);
  } catch (err) {
    console.error('[estimate-preview] 이미지 저장 실패:', err);
    if (isIosLike()) {
      showOriginalInstead(view, true, 'iPhone/Safari에서 이미지 저장용 캡처가 지연되어 원본 견적서를 표시합니다. 화면 캡처 또는 다시 시도를 이용해 주세요.');
    } else {
      alert(`이미지 저장 중 오류가 발생했습니다.\n${errorText(err)}`);
    }
  } finally {
    btn.innerHTML = originalHTML;
    btn.disabled = false;
  }
}

export function bindExportButton(view: EstimateView): void {
  const btn = document.querySelector<HTMLButtonElement>('#btn-est-export');
  btn?.addEventListener('click', () => { void exportEstimate(view, btn); });
}

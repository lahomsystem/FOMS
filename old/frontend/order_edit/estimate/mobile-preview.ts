/** 견적서를 그림으로 떠서 휴대폰 화면과 큰 창에 보인다. */
import { html, NOTHING, setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';
import { captureEstimateDataUrl, waitForPreviewImageReady } from './capture';
import type { CompanyInfo, PaymentInfo } from './sheet';
import {
  type EstimateItem,
  type ManualRow,
  canShareEstimateFile,
  ensureEstimatePreviewModalZoomReset,
  estimateImageToFile,
  hideSection,
  isIosLike,
  isMobileEstimateView,
  showSection,
} from './words';

/** 제2공장으로 바꾸면 견적서에 적는 회사와 계좌가 달라져 둘 다 받아 둔다. */
export interface Variants<T> {
  default?: T | null;
  factory2?: T | null;
}

/** 서버가 준 품목. 금액이 비면 단가를 보인다. */
export interface SheetItem extends EstimateItem {
  unit_price?: unknown;
}

/**
 * 화면에 열린 견적서 하나. 화면을 열 때마다 새로 만들어 넘긴다.
 * 그래야 다른 화면으로 옮긴 뒤에 온 답이 새 화면의 값을 바꾸지 않는다.
 */
export interface EstimateView {
  /** 서버에서 받아 채웠다. */
  loaded: boolean;
  /** 받은 뒤에 주문서를 고쳐 다시 받아야 한다. */
  dirty: boolean;
  isLahom: boolean;
  factory2: boolean;
  companyInfos: Variants<CompanyInfo> | null;
  paymentInfos: Variants<PaymentInfo> | null;
  items: SheetItem[];
  manualRows: ManualRow[];
  saveTimer: number;
  /** 떠 둔 그림의 주소. 없으면 빈 글이다. */
  imageUrl: string;
  capturing: Promise<void> | null;
  /** 그림을 뜨지 못해 견적서를 그대로 보인다. */
  showsOriginal: boolean;
}

export const newEstimateView = (): EstimateView => ({
  loaded: false,
  dirty: true,
  isLahom: false,
  factory2: false,
  companyInfos: null,
  paymentInfos: null,
  items: [],
  manualRows: [],
  saveTimer: 0,
  imageUrl: '',
  capturing: null,
  showsOriginal: false,
});

interface PreviewOptions {
  /** 없으면 떠 둔 그림을 보이고, 그것도 없으면 새로 뜬다. */
  dataUrl?: string;
  filename?: string;
  /** 그림 위에 적는 안내. */
  hint?: string;
}

type BindImageZoom = (body: HTMLElement, hooks: { ensureModalReset: () => void }) => void;

export function errorText(err: unknown): string {
  return (err as { message?: string } | null)?.message || String(err);
}

export function setImageUrl(view: EstimateView, url: string): void {
  if (view.imageUrl.startsWith('blob:')) URL.revokeObjectURL(view.imageUrl);
  view.imageUrl = url;
}

/** 견적서 내용이 달라졌으니 떠 둔 그림을 버린다. */
export function dropImage(view: EstimateView): void {
  setImageUrl(view, '');
  view.showsOriginal = false;
}

export function showOriginalInstead(view: EstimateView, active: boolean, message?: string): void {
  const text = document.getElementById('est-mobile-preview-fallback-msg');
  if (text && message) text.textContent = message;

  view.showsOriginal = active;
  if (!isMobileEstimateView()) {
    hideSection('est-mobile-preview-fallback');
    return;
  }

  if (active) {
    hideSection('est-mobile-preview');
    showSection('est-mobile-preview-fallback');
    showSection('est-viewport');
    return;
  }
  hideSection('est-mobile-preview-fallback');
  if (!isIosLike()) hideSection('est-viewport');
}

/** 넓은 화면에는 견적서를, 휴대폰에는 그림을 보인다. 아이폰은 그림을 미리 뜨지 않아 견적서를 보인다. */
export function applyEstimateViewMode(view: EstimateView): void {
  if (!isMobileEstimateView()) {
    hideSection('est-mobile-preview');
    hideSection('est-mobile-preview-fallback');
    showSection('est-viewport');
    return;
  }
  if (view.showsOriginal) showSection('est-mobile-preview-fallback');
  else hideSection('est-mobile-preview-fallback');
  if (view.showsOriginal || isIosLike()) showSection('est-viewport');
  else hideSection('est-viewport');
}

async function captureForPhone(view: EstimateView, img: HTMLImageElement): Promise<void> {
  try {
    const url = await captureEstimateDataUrl({ preferBlobUrl: true });
    if (!url) {
      showOriginalInstead(view, true, 'iPhone/Safari에서 이미지 미리보기를 만들 수 없어 원본 견적서를 표시합니다.');
      return;
    }
    setImageUrl(view, url);
    img.alt = '견적서 미리보기';
    if (await waitForPreviewImageReady(img, url)) {
      showSection('est-mobile-preview');
      return;
    }
    setImageUrl(view, '');
    showOriginalInstead(view, true, '이미지 미리보기 표시 중 오류가 발생하여 원본 견적서를 표시합니다.');
  } catch (err) {
    console.error('[estimate-preview] mobile capture error:', err);
    showOriginalInstead(view, true, '이미지 미리보기 생성 중 오류가 발생하여 원본 견적서를 표시합니다.');
  }
}

export function refreshMobilePreview(view: EstimateView): Promise<void> {
  const img = document.querySelector<HTMLImageElement>('#est-mobile-preview-img');
  if (!isMobileEstimateView() || !document.getElementById('est-mobile-preview') || !img) return Promise.resolve();

  hideSection('est-mobile-preview');
  showOriginalInstead(view, false);
  setImageUrl(view, '');

  if (isIosLike()) {
    showSection('est-viewport');
    return Promise.resolve();
  }
  view.capturing ??= captureForPhone(view, img).finally(() => { view.capturing = null; });
  return view.capturing;
}

function showImage(modalEl: HTMLElement, body: HTMLElement, dataUrl: string, { hint, filename }: PreviewOptions): void {
  if (!dataUrl) return;
  setHtml(body, html`${hint ? html`<p class="text-muted small text-center mb-2">${hint}</p>` : NOTHING}
    <img src="${dataUrl}" alt="견적서" class="img-fluid rounded erp-attachment-preview-img" draggable="false">`);
  ask<BindImageZoom>('fomsBindAttachmentPreviewImageZoom')?.(body, { ensureModalReset: ensureEstimatePreviewModalZoomReset });
  ensureEstimatePreviewModalZoomReset();
  setupPhotoSaveButton(dataUrl, filename);
  // 창을 띄우는 bootstrap 은 모든 화면이 먼저 싣는다.
  window.bootstrap!.Modal!.getOrCreateInstance!(modalEl).show();
}

export function openEstimatePreviewModal(view: EstimateView, options: PreviewOptions = {}): void {
  const modalEl = document.getElementById('erpEstimatePreviewModal');
  const body = document.getElementById('erp-estimate-preview-body');
  if (!modalEl || !body) return;

  const ready = options.dataUrl || view.imageUrl;
  if (ready) {
    showImage(modalEl, body, ready, options);
    return;
  }
  void refreshMobilePreview(view).then(() => showImage(modalEl, body, view.imageUrl, options));
}

/**
 * 창 안의 [사진에 저장] 단추를 이번 그림에 맞춰 둔다.
 * 아이폰은 단추를 누른 그 자리에서 불러야 공유 창을 연다. 그림을 뜨느라 기다린 뒤에 부르면 열지 않으므로,
 * 그림을 다 뜬 다음 이 단추를 한 번 더 누르게 한다.
 */
function setupPhotoSaveButton(imageUrl: string, filename?: string): void {
  const btn = document.querySelector<HTMLButtonElement>('#btn-est-preview-save');
  if (!btn) return;

  // 눌러도 아무 일이 없는 단추를 보이면 저장이 안 된다고 여긴다.
  btn.hidden = !canShareEstimateFile();
  if (btn.hidden) return;
  btn.disabled = false;
  btn.dataset.estImageUrl = imageUrl;
  btn.dataset.estFilename = filename || '견적서.png';

  if (btn.dataset.estSaveBound === '1') return;
  btn.dataset.estSaveBound = '1';
  btn.addEventListener('click', () => { void shareEstimateImage(btn); });
}

async function shareEstimateImage(btn: HTMLButtonElement): Promise<void> {
  const imageUrl = btn.dataset.estImageUrl || '';
  const filename = btn.dataset.estFilename || '견적서.png';
  if (!imageUrl) return;

  const originalHTML = btn.innerHTML;
  btn.disabled = true;
  try {
    const file = await estimateImageToFile(imageUrl, filename);
    if (!navigator.canShare({ files: [file] })) throw new Error('이 브라우저가 이미지 공유를 지원하지 않습니다.');
    await navigator.share({ files: [file], title: filename });
  } catch (err) {
    // 공유 창을 그냥 닫은 것은 실패가 아니다.
    if ((err as { name?: string } | null)?.name === 'AbortError') return;
    console.error('[estimate-preview] 사진 저장 공유 실패:', err);
    alert(`사진에 저장하지 못했습니다.\n이미지를 길게 눌러 저장하거나 화면 캡처를 이용해 주세요.\n${errorText(err)}`);
  } finally {
    btn.disabled = false;
    btn.innerHTML = originalHTML;
  }
}

/** 휴대폰의 작은 그림을 누르면 크게 보인다. */
export function bindMobilePreview(view: EstimateView): void {
  const card = document.getElementById('est-mobile-preview');
  if (!card) return;
  card.addEventListener('click', () => openEstimatePreviewModal(view));
  card.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' && e.key !== ' ') return;
    e.preventDefault();
    openEstimatePreviewModal(view);
  });
}

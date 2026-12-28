/** 미리 보기 창 안의 사진을 확대하고 옮긴다. 주문서와 모바일 상세가 옛 이름으로 부른다. */
import { offer } from '../../shell/hub';
import { openAttachmentPreviewFullscreen } from './preview-fullscreen';
import { listenToDrag, listenToZoom } from './preview-gestures';
import { bindModalZoomReset } from './preview-modal';
import { applyZoom, resetZoom } from './preview-scale';
import { listenToTaps, type FullscreenSource, type TapImage, type TapPlace } from './preview-tap';

const STAGE = 'erp-attachment-preview-zoom-stage';
const forOldScripts = { forOldScripts: true };

export interface ZoomOptions {
  ensureModalReset?: () => void;
  fullscreen?: FullscreenSource | null;
}

/** 사진을 감싸는 칸. 없으면 만들어 끼운다. */
function stageOf(img: HTMLElement): HTMLElement {
  const parent = img.parentElement;
  if (parent?.classList.contains(STAGE)) return parent;
  const stage = document.createElement('div');
  stage.className = STAGE;
  img.before(stage);
  stage.appendChild(img);
  return stage;
}

function dress(img: TapImage): void {
  img.classList.add('erp-attachment-preview-img');
  img.setAttribute('role', 'button');
  img.setAttribute('tabindex', '0');
  img.style.display = 'block';
  img.draggable = false;
}

function listen(place: TapPlace): void {
  const note = { justDragged: false };
  listenToTaps(place, note);
  listenToZoom(place);
  listenToDrag(place, note);
}

function bindImageZoom(body: HTMLElement | null, given?: ZoomOptions | null): void {
  const img = body?.querySelector<TapImage & { _erpPreviewZoomBound?: boolean }>('img');
  if (!body || !img) return;
  given?.ensureModalReset?.();
  dress(img);
  const stage = stageOf(img);
  resetZoom(img);
  // 같은 사진을 다시 묶어도 새로 받은 목록을 쓴다.
  img._fomsPreviewFullscreenOption = given?.fullscreen || null;
  if (img._fomsPreviewFullscreenOption && window.GlobalImageViewer?.open) img.title = '클릭하면 전체화면으로 봅니다';
  if (img._erpPreviewZoomBound) return;
  img._erpPreviewZoomBound = true;
  listen({ img, stage, modal: body.closest('.modal') });
}

offer('fomsOpenAttachmentPreviewFullscreen', openAttachmentPreviewFullscreen, forOldScripts);
offer('fomsResetAttachmentPreviewZoom', resetZoom, forOldScripts);
offer('fomsApplyAttachmentPreviewZoom', applyZoom, forOldScripts);
offer('fomsBindAttachmentPreviewImageZoom', bindImageZoom, forOldScripts);
offer('fomsBindAttachmentPreviewModalZoomReset', bindModalZoomReset, forOldScripts);

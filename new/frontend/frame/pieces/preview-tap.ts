/** 미리 보기 사진을 누르면 전체 화면으로 연다. 열 수 없으면 제자리에서 두 배로 키운다. */
import { isFullscreenOpen, openAttachmentPreviewFullscreen, type FullscreenRequest } from './preview-fullscreen';
import { toggleTapZoom, type PreviewImage } from './preview-scale';

/** 두 번 누르기인지 보려고 기다리는 시간. */
const DOUBLE_TAP_WAIT = 250;

/** 넘길 파일들. 누를 때마다 새 목록이 필요하면 함수로 준다. */
export type FullscreenSource = FullscreenRequest | ((img: HTMLImageElement) => FullscreenRequest | null);

export type TapImage = PreviewImage & { _fomsPreviewFullscreenOption?: FullscreenSource | null };

export interface TapPlace {
  img: TapImage;
  stage: HTMLElement;
  modal: Element | null;
}

/** 끌고 나면 브라우저가 누름도 함께 보낸다. 그 한 번을 건너뛰려고 적어 둔다. */
export interface DragNote {
  justDragged: boolean;
}

function requestFrom({ img, modal }: TapPlace): FullscreenRequest | null {
  const source = img._fomsPreviewFullscreenOption;
  if (!source) return null;
  let given: FullscreenRequest | null;
  try {
    given = typeof source === 'function' ? source(img) : source;
  } catch {
    return null;
  }
  if (!given?.files?.length) return null;
  return { files: given.files, index: given.index, modalEl: given.modalEl || modal, returnFocus: given.returnFocus || img };
}

export function listenToTaps(place: TapPlace, note: DragNote): void {
  const { img, stage } = place;
  let waiting: number | undefined;
  const openOrZoom = (): void => {
    if (!openAttachmentPreviewFullscreen(requestFrom(place))) toggleTapZoom(img, stage);
  };

  img.addEventListener('click', (event) => {
    event.preventDefault();
    if (note.justDragged) {
      note.justDragged = false;
      return;
    }
    window.clearTimeout(waiting);
    if (openAttachmentPreviewFullscreen(requestFrom(place))) return;
    waiting = window.setTimeout(() => toggleTapZoom(img, stage), DOUBLE_TAP_WAIT);
  });
  img.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    openOrZoom();
  });
  img.addEventListener('dblclick', (event) => {
    event.preventDefault();
    window.clearTimeout(waiting);
    if (!isFullscreenOpen()) openOrZoom();
  });
}

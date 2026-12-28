/** 미리 보기 창에 놓인 사진의 배율과 자리. */
const MIN_SCALE = 1;
const MAX_SCALE = 4;
const TAP_SCALE = 2;
/** 이만큼은 확대로 치지 않는다. */
const NEARLY_ONE = MIN_SCALE + 0.05;
const EXPANDED = 'erp-attachment-preview-img--expanded';
export const DRAGGING = 'erp-attachment-preview-img--dragging';

export interface ZoomState {
  scale: number;
  tx: number;
  ty: number;
}

export type PreviewImage = HTMLImageElement & { _erpPreviewZoomState?: ZoomState };

/** 사진마다 하나씩 붙여 둔 값. 없으면 원래 크기에서 시작한다. */
export function zoomOf(img: PreviewImage): ZoomState {
  return img._erpPreviewZoomState ??= { scale: MIN_SCALE, tx: 0, ty: 0 };
}

export const isZoomed = (img: PreviewImage): boolean => zoomOf(img).scale > NEARLY_ONE;

/** 확대하지 않았을 때 화면에 놓이는 크기. */
function measureBaseDisplaySize(img: PreviewImage): { width: number; height: number } {
  const before = img.style.transform;
  img.style.transform = 'none';
  const size = { width: img.offsetWidth, height: img.offsetHeight };
  img.style.transform = before;
  return size;
}

function clampPan(img: PreviewImage, stage: HTMLElement): void {
  const zoom = zoomOf(img);
  if (!isZoomed(img)) {
    zoom.tx = 0;
    zoom.ty = 0;
    return;
  }
  const { clientWidth, clientHeight } = stage;
  if (!clientWidth || !clientHeight) return;
  const base = measureBaseDisplaySize(img);
  const mostX = Math.max(0, (base.width * zoom.scale - clientWidth) / 2);
  const mostY = Math.max(0, (base.height * zoom.scale - clientHeight) / 2);
  zoom.tx = Math.min(mostX, Math.max(-mostX, zoom.tx));
  zoom.ty = Math.min(mostY, Math.max(-mostY, zoom.ty));
}

/** `stage` 를 넘기면 사진이 그 칸 밖으로 다 나가지 않게 묶는다. */
export function applyZoom(img: PreviewImage, stage?: HTMLElement | null): void {
  if (stage) clampPan(img, stage);
  const { scale, tx, ty } = zoomOf(img);
  img.style.transform = `translate(${tx}px, ${ty}px) scale(${scale})`;
  const zoomed = isZoomed(img);
  img.classList.toggle(EXPANDED, zoomed);
  img.setAttribute('aria-label', zoomed ? '이미지 이동·축소 (드래그 또는 탭)' : '이미지 확대');
}

export function resetZoom(img: PreviewImage | null): void {
  if (!img) return;
  img._erpPreviewZoomState = { scale: MIN_SCALE, tx: 0, ty: 0 };
  img.classList.remove(EXPANDED, DRAGGING);
  img.style.transition = '';
  applyZoom(img);
}

export function scaleBy(img: PreviewImage, stage: HTMLElement, change: number): void {
  const zoom = zoomOf(img);
  zoom.scale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, zoom.scale + change));
  applyZoom(img, stage);
}

export function toggleTapZoom(img: PreviewImage, stage: HTMLElement): void {
  if (isZoomed(img)) {
    resetZoom(img);
    return;
  }
  zoomOf(img).scale = TAP_SCALE;
  applyZoom(img, stage);
}

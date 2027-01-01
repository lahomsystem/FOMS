/** 현장 상세의 도면. 작은 그림을 누르면 큰 도면이 바뀌고, 큰 도면을 누르면 크게 보기 창이 열린다. */
import { ask } from '../../shell/hub';

/** 분할시공 현장에서 다른 차수의 도면을 접어 둔 상태인지. */
function isFolded(root: Element): boolean {
  return root.querySelector<HTMLElement>('[data-fld-rounds]')?.hidden === true;
}

/** 크게 보기 스크립트가 제가 맡은 사진 묶음에 남기는 표시. */
type Gallery = HTMLElement & { _fomsErpAttachmentPreviewGalleryBound?: boolean };

function indexOf(thumb: HTMLElement): number {
  const index = parseInt(thumb.getAttribute('data-fld-thumb') || '0', 10);
  return Number.isNaN(index) || index < 0 ? 0 : index;
}

function showOnStage(stage: HTMLElement, thumb: HTMLElement, src: string, total: number): void {
  const index = indexOf(thumb);
  stage.setAttribute('data-fld-index', String(index));
  stage.setAttribute('href', src);
  const image = stage.querySelector<HTMLImageElement>('[data-fld-drawing-img]');
  if (image) {
    // PDF 는 그림으로 못 그리므로 대신 보일 그림이 따로 적혀 있다.
    image.src = thumb.getAttribute('data-fld-pic') || src;
    image.alt = thumb.getAttribute('data-fld-title') || '도면';
  }
  const count = stage.querySelector('[data-fld-drawing-count]');
  if (count) count.textContent = `${index + 1} / ${total}`;
}

export function selectDrawing(thumb: HTMLElement): void {
  const root = thumb.closest('[data-fld-detail]');
  if (!root) return;
  const src = thumb.getAttribute('data-fld-src') || '';
  const stage = root.querySelector<HTMLElement>('[data-fld-drawing-stage]');
  const thumbs = root.querySelectorAll('[data-fld-thumb]');
  const shown = isFolded(root) ? root.querySelectorAll('[data-fld-thumb]:not([data-fld-other])') : thumbs;
  if (stage && src) showOnStage(stage, thumb, src, shown.length);
  for (const each of thumbs) {
    each.classList.toggle('fld-detail__thumb--selected', each === thumb);
    each.setAttribute('aria-pressed', each === thumb ? 'true' : 'false');
  }
}

/** 다른 차수의 도면을 펴거나 접은 뒤 장수를 다시 적는다. 접으면 이번 차수의 첫 도면으로 돌아간다. */
export function settleRounds(root: Element): void {
  const index = isFolded(root) ? '0' : root.querySelector('[data-fld-drawing-stage]')?.getAttribute('data-fld-index') || '0';
  const thumb = root.querySelector<HTMLElement>(`[data-fld-thumb="${index}"]`);
  if (thumb) selectDrawing(thumb);
}

/** 크게 보기 스크립트가 없거나 PDF 라서 묶음에 없는 도면이면 링크 그대로 새 창에서 열리게 둔다. */
export function openDrawingViewer(event: Event, stage: HTMLElement): void {
  const root = stage.closest('[data-fld-detail]');
  if (!root) return;
  const gallery = (isFolded(root) ? root.querySelector<Gallery>('[data-fld-gallery="round"]') : null)
    ?? root.querySelector<Gallery>('[data-fld-gallery]');
  if (!gallery) return;
  ask<(box: Element | null) => void>('fomsMountErpAttachmentPreviewGalleries')?.(root);
  if (!gallery._fomsErpAttachmentPreviewGalleryBound) return;
  const href = stage.getAttribute('href') || '';
  const same = Array.from(gallery.querySelectorAll<HTMLElement>('[data-foms-erp-attachment-view-url]'))
    .find((node) => node.getAttribute('data-foms-erp-attachment-view-url') === href);
  if (!same) return;
  event.preventDefault();
  same.click();
}

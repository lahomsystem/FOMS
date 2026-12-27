/** 주문 상세의 첨부를 작은 그림으로 늘어놓고, 누르면 크게 연다. */
import { offer } from '../../shell/hub';
import { escaped, page, sanitizeAttachmentUrl } from './detail-files';
import type { DetailFile, OrderId } from './detail-files';

/** 누르거나 옆으로 넘길 때 쓸 값은 요소에 적어 둔다. 주소는 작은 그림이 아니라 원본이다. */
function thumbHtml(file: DetailFile): string {
  const name = escaped(file.filename || '');
  const viewUrl = sanitizeAttachmentUrl(file.view_url || '');
  const picture = sanitizeAttachmentUrl(file.small_url || file.thumbnail_view_url || viewUrl);
  const downloadUrl = sanitizeAttachmentUrl(file.download_url || viewUrl);
  const fileType = file.file_type || 'image';
  const data = ` role="button" tabindex="0" data-att-id="${Number(file.id || 0)}" data-view-url="${escaped(viewUrl)}"`
    + ` data-download-url="${escaped(downloadUrl)}" data-filename="${name}" data-file-type="${escaped(String(fileType))}"`;
  if (fileType === 'video' && viewUrl) {
    return `<div class="erp-attach-thumb"${data}><div class="erp-attach-thumb-video-bg">`
      + `<video src='${escaped(viewUrl)}' preload="metadata" class="erp-attach-thumb-media"></video></div>`
      + '<div class="erp-attach-thumb-play-badge"><i class="fas fa-play"></i></div></div>';
  }
  if (fileType === 'file' || !picture) {
    return `<div class="erp-attach-thumb erp-attach-thumb-file-bg d-flex align-items-center justify-content-center"${data}>`
      + '<i class="fas fa-file-alt text-secondary"></i></div>';
  }
  return `<div class="erp-attach-thumb"${data}><img src='${escaped(picture)}' class="erp-attach-thumb-img" alt='${name}'></div>`;
}

export function buildMainAttachThumbsHtml(_orderId: OrderId, aList: DetailFile[]): string {
  if (aList.length <= 0) return '<div class="text-muted small mt-2">첨부 없음</div>';
  return `<div class="d-flex flex-wrap gap-1 mt-2" data-foms-attach-strip>${aList.map(thumbHtml).join('')}</div>`;
}

const THUMB = '.erp-attach-thumb[data-view-url]';

const thumbAt = (target: EventTarget | null): HTMLElement | null =>
  target instanceof Element ? target.closest<HTMLElement>(`[data-foms-attach-strip] ${THUMB}`) : null;

const read = (thumb: Element, name: string): string => thumb.getAttribute(`data-${name}`) || '';

function isViewerType(thumb: Element): boolean {
  return ['image', 'video'].includes((read(thumb, 'file-type') || 'image').toLowerCase());
}

/** 함께 늘어놓은 그림과 영상을 모두 넘겨 볼 수 있게 연다. 문서이거나 하나뿐이면 열지 않고 false 를 준다. */
function openTogether(thumb: HTMLElement): boolean {
  const all = [...thumb.closest('[data-foms-attach-strip]')?.querySelectorAll<HTMLElement>(THUMB) ?? []].filter(isViewerType);
  const viewer = page.GlobalImageViewer;
  if (!isViewerType(thumb) || all.length <= 1 || !viewer?.open) return false;
  const files = all.map((one) => ({
    view_url: read(one, 'view-url'),
    download_url: read(one, 'download-url') || read(one, 'view-url'),
    filename: read(one, 'filename') || '이미지',
  }));
  viewer.open(files, Math.max(0, all.indexOf(thumb)));
  return true;
}

function onClick(event: MouseEvent): void {
  const thumb = thumbAt(event.target);
  if (!thumb) return;
  event.preventDefault();
  if (openTogether(thumb) || typeof page.openAttachmentPreviewModal !== 'function') return;
  const viewUrl = read(thumb, 'view-url');
  page.openAttachmentPreviewModal(
    Number(read(thumb, 'att-id') || 0), viewUrl, read(thumb, 'download-url') || viewUrl, read(thumb, 'filename'), read(thumb, 'file-type') || 'image',
  );
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key !== 'Enter' && event.key !== ' ') return;
  const thumb = thumbAt(event.target);
  if (!thumb) return;
  event.preventDefault();
  thumb.click();
}

/** 문서에 한 번만 건다. 화면을 옮겨도 남아서 새로 그린 첨부에도 듣는다. */
export function bindThumbs(): void {
  if (page.__FOMS_MAIN_ATTACH_STRIP_BOUND) return;
  offer('__FOMS_MAIN_ATTACH_STRIP_BOUND', true, { forOldScripts: true });
  document.addEventListener('click', onClick); // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
  document.addEventListener('keydown', onKeydown); // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
}

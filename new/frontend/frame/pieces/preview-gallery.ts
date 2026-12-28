/** 주문 카드에 놓인 작은 사진들. 누르면 미리 보기를 열고, 여러 장이면 넘겨 볼 수 있게 묶어서 연다. */
import { openBigPhotos } from '../../shell/shared-scripts';
import type { Photo } from './big-viewer';
import { openErpAttachmentPreviewModal } from './preview-window';

/** 카드에는 보이지 않고 넘겨 볼 때만 나오는 사진. */
const GALLERY_ONLY = '.queue-card__attach-thumb--gallery-only, .foms-queue-card-v2__attach-thumb--gallery-only';

type Gallery = HTMLElement & { _fomsErpAttachmentPreviewGalleryBound?: boolean };

interface SmallPreview {
  viewUrl?: string;
  downloadUrl?: string;
  label?: string;
  readOnly?: boolean;
}

/** 사진 한 장을 이름표와 함께 연다. */
export function openErpAttachmentPreview(given?: SmallPreview | null): boolean {
  return openErpAttachmentPreviewModal({
    viewUrl: given?.viewUrl, downloadUrl: given?.downloadUrl, filename: given?.label, fileType: 'image', readOnly: given?.readOnly,
  });
}

const read = (node: Element, name: string): string => node.getAttribute(`data-foms-erp-attachment-${name}`) || '';

function photosOf(nodes: HTMLElement[]): Photo[] {
  return nodes
    .map((node) => ({ view_url: read(node, 'view-url'), download_url: read(node, 'download-url'), filename: read(node, 'label') || '이미지' }))
    .filter((photo) => photo.view_url);
}

function openGalleryAt(nodes: HTMLElement[], index: number): boolean {
  const photos = photosOf(nodes);
  if (!window.GlobalImageViewer?.open || !photos.length) return false;
  openBigPhotos(photos, index < photos.length ? index : 0);
  return true;
}

/** 처음 묶는 것이면 표시를 남기고 true 를 돌려준다. */
function claim(node: HTMLElement): boolean {
  if (node.dataset.fomsErpAttachmentPreviewBound === '1') return false;
  node.dataset.fomsErpAttachmentPreviewBound = '1';
  return true;
}

function onEnter(node: HTMLElement, act: (event: Event) => void): void {
  node.addEventListener('keydown', (event) => { if (event.key === 'Enter' || event.key === ' ') act(event); });
}

function bindPhoto(node: HTMLElement, nodes: HTMLElement[], readOnly: boolean): void {
  node.style.cursor = 'pointer';
  node.setAttribute('role', 'button');
  node.setAttribute('tabindex', '0');
  onEnter(node, (event) => {
    event.preventDefault();
    node.click();
  });
  const photos = photosOf(nodes);
  node.addEventListener('click', (event) => {
    event.preventDefault();
    event.stopPropagation();
    const viewUrl = read(node, 'view-url');
    const place = photos.findIndex((photo) => photo.view_url === viewUrl);
    if (readOnly && photos.length > 1 && openGalleryAt(nodes, Math.max(0, place))) return;
    openErpAttachmentPreview({ viewUrl, downloadUrl: read(node, 'download-url'), label: read(node, 'label'), readOnly });
  });
}

/** '+N' 을 누르면 카드에 다 못 보여 준 첫 사진부터 연다. */
function bindMore(more: HTMLElement, nodes: HTMLElement[]): void {
  const openRest = (event: Event): void => {
    event.preventDefault();
    event.stopPropagation();
    const firstHidden = nodes.findIndex((node) => node.matches(GALLERY_ONLY));
    if (!openGalleryAt(nodes, firstHidden < 0 ? nodes.length : firstHidden)) nodes[0]?.click();
  };
  more.addEventListener('click', openRest);
  onEnter(more, openRest);
}

function bindGallery(gallery: Gallery): void {
  if (gallery._fomsErpAttachmentPreviewGalleryBound) return;
  gallery._fomsErpAttachmentPreviewGalleryBound = true;
  const readOnly = gallery.getAttribute('data-foms-erp-attachment-preview-readonly') === 'true';
  const nodes = Array.from(gallery.querySelectorAll<HTMLElement>('[data-foms-erp-attachment-view-url]'));
  nodes.filter(claim).filter((node) => !node.matches(GALLERY_ONLY)).forEach((node) => bindPhoto(node, nodes, readOnly));
  const more = gallery.querySelector<HTMLElement>('[data-foms-erp-attachment-preview-more]');
  if (more && claim(more)) bindMore(more, nodes);
}

export function mountGalleries(root?: ParentNode | null): void {
  (root || document).querySelectorAll<Gallery>('[data-foms-erp-attachment-preview-gallery]').forEach(bindGallery);
}

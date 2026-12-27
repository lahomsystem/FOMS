/** 첨부를 크게 보고 앞뒤로 넘긴다. */
import { ask, offer } from '../../shell/hub';
import { attachmentsCacheInUse } from './attachment-list';
import { currentRevisionOrderId } from './drawing';
import { openDrawingRevisionViewer } from './drawing-targets';
import type { Attachment, ImageViewer, ViewerFile } from './types';

/** 주문 대시보드에서만 참이다. 생산 · 시공처럼 표시가 없는 화면에서는 교체된 옛 도면을 숨긴다. */
export function attachmentsShowSupersededOnPage(): boolean {
  return !!document.querySelector('[data-attachments-show-superseded="1"]');
}

/** 도면팀이 마지막으로 준 도면을 전달한 차례대로 맨 앞에, 교체된 옛 도면은 맨 뒤에 둔다. 나머지는 받은 차례 그대로다. */
export function orderAttachmentsCurrentFirst(list: Attachment[]): Attachment[] {
  const finals = list.filter((a) => !a.is_superseded && a.drawing_final_rank)
    .sort((x, y) => Number(x.drawing_final_rank) - Number(y.drawing_final_rank));
  const others = list.filter((a) => !a.is_superseded && !a.drawing_final_rank);
  return finals.concat(others, list.filter((a) => a.is_superseded));
}

function isImage(a: Attachment | null): boolean {
  if (!a) return false;
  if (String(a.file_type || '').toLowerCase() === 'image') return true;
  const probe = String(a.view_url || a.filename || '').toLowerCase();
  return /\.(jpg|jpeg|png|gif|webp|bmp|svg|heic|heif)(\?|$)/.test(probe);
}

const toViewerFile = (a: Attachment): ViewerFile => ({
  view_url: a.view_url || '',
  download_url: a.download_url || (a.view_url || ''),
  filename: a.filename || '이미지',
  file_type: 'image',
  key: a.storage_key || '',
});

/** 누른 사진이 묶음의 몇 번째인지 찾는다. 번호로 못 찾거나 맨 앞이면 주소로 한 번 더 찾는다. */
function findStart(images: Attachment[], files: ViewerFile[], attachmentId: number | string, viewUrl: string): number {
  const byId = attachmentId ? images.findIndex((a) => Number(a.id || 0) === Number(attachmentId)) : -1;
  if (byId > 0) return byId;
  return Math.max(0, files.findIndex((file) => String(file.view_url) === String(viewUrl)));
}

/** 첨부 하나를 크게 연다. 같은 주문에 받아 둔 사진이 더 있으면 함께 넣어 좌우로 넘길 수 있게 한다. */
function openAttachmentPreviewModal(attachmentId: number | string, viewUrl: string, downloadUrl: string, filename: string, fileType: string): void {
  const viewer = ask<ImageViewer>('GlobalImageViewer');
  if (!viewer) {
    console.error('GlobalImageViewer not found');
    alert('이미지 뷰어를 불러올 수 없습니다.');
    return;
  }
  const orderId = Number(/\/orders\/(\d+)\//.exec(String(viewUrl || ''))?.[1] ?? 0);
  const cached = (orderId && attachmentsCacheInUse()[orderId]) || [];
  if (String(fileType || '').toLowerCase() === 'image' && cached.length > 1) {
    const images = cached.filter(isImage);
    const files = images.map(toViewerFile).filter((file) => !!file.view_url);
    if (files.length > 1) {
      viewer.open(files, findStart(images, files, attachmentId, viewUrl));
      return;
    }
  }
  viewer.open([{ view_url: viewUrl, download_url: downloadUrl, filename, file_type: fileType }], 0);
}

const EXPAND_BOUND = '__DRAWING_REVISION_PREVIEW_EXPAND_BOUND';

/** 도면 수정 요청 창의 '전체화면' 단추. 문서에 한 번만 건다. */
function bindExpandButton(): void {
  if (ask<boolean>(EXPAND_BOUND)) return;
  offer(EXPAND_BOUND, true, { forOldScripts: true });
  const button = document.getElementById('drawing-revision-preview-expand');
  button?.addEventListener('click', () => {
    const picked = document.querySelector<HTMLSelectElement>('#drawing-revision-target-key');
    const key = button.dataset.focusKey || picked?.value || '';
    if (currentRevisionOrderId) openDrawingRevisionViewer(currentRevisionOrderId, key);
  });
}

let started = false;

export function startDashboardAttachments(): void {
  if (started) return;
  started = true;
  offer('openAttachmentPreviewModal', openAttachmentPreviewModal, { forOldScripts: true });
  bindExpandButton();
}

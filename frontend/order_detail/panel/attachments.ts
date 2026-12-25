/** 첨부를 크게 보고 앞뒤로 넘긴다. */
import { offer } from '../../shell/hub';
import { __currentRevisionOrderId } from './drawing';
import { __attachmentsCache } from './attachment-list';
import { openDrawingRevisionViewer } from './drawing-targets';

// R4 페이지 표시 — 주문 대시보드 루트에만 있다(생산·시공·기타 화면은 없음 = 숨김).
export function attachmentsShowSupersededOnPage() {
  return !!document.querySelector('[data-attachments-show-superseded="1"]');
}

// 도면팀 최종본(drawing_final_rank)은 전달 순번대로 맨 앞, 교체된 옛 도면(is_superseded)은
// 뒤로 보낸다(나머지는 원래 순서 유지 — 주문 화면 erpLoadAttachments 와 같은 규칙).
export function orderAttachmentsCurrentFirst(list) {
  const finals = list.filter((a) => !a.is_superseded && a.drawing_final_rank)
    .sort((x, y) => x.drawing_final_rank - y.drawing_final_rank);
  const others = list.filter((a) => !a.is_superseded && !a.drawing_final_rank);
  return finals.concat(others, list.filter((a) => a.is_superseded));
}

// GlobalImageViewer로 연결하는 레거시 호환 함수
function openAttachmentPreviewModal(attachmentId, viewUrl, downloadUrl, filename, fileType) {
  if (window.GlobalImageViewer) {
    const singleFile = {
      view_url: viewUrl,
      download_url: downloadUrl,
      filename: filename,
      file_type: fileType
    };

    // 같은 주문의 첨부 캐시가 있으면 이미지 묶음으로 열어 좌우 이동 가능하게 처리
    const orderMatch = String(viewUrl || '').match(/\/orders\/(\d+)\//);
    const orderId = orderMatch ? Number(orderMatch[1]) : 0;
    const cached = orderId ? (__attachmentsCache[orderId] || []) : [];

    const isImage = (a) => {
      if (!a) return false;
      const ft = String(a.file_type || '').toLowerCase();
      if (ft === 'image') return true;
      const probe = String(a.view_url || a.filename || '').toLowerCase();
      return /\.(jpg|jpeg|png|gif|webp|bmp|svg|heic|heif)(\?|$)/.test(probe);
    };

    if (String(fileType || '').toLowerCase() === 'image' && Array.isArray(cached) && cached.length > 1) {
      const imageFiles = cached
        .filter(isImage)
        .map((a) => ({
          view_url: a.view_url || '',
          download_url: a.download_url || (a.view_url || ''),
          filename: a.filename || '이미지',
          file_type: 'image',
          key: a.storage_key || ''
        }))
        .filter((a) => !!a.view_url);

      if (imageFiles.length > 1) {
        let startIndex = 0;
        if (attachmentId) {
          const idxById = cached.filter(isImage).findIndex((a) => Number(a.id || 0) === Number(attachmentId));
          if (idxById >= 0) startIndex = idxById;
        }
        if (startIndex === 0) {
          const idxByUrl = imageFiles.findIndex((a) => String(a.view_url) === String(viewUrl));
          if (idxByUrl >= 0) startIndex = idxByUrl;
        }
        window.GlobalImageViewer.open(imageFiles, startIndex);
        return;
      }
    }

    // 기본: 단일 파일로 열기
    window.GlobalImageViewer.open([singleFile], 0);
  } else {
    console.error('GlobalImageViewer not found');
    alert('이미지 뷰어를 불러올 수 없습니다.');
  }
}

export function startDashboardAttachments(): void {
  offer('openAttachmentPreviewModal', openAttachmentPreviewModal, { forOldScripts: true });
  if (!window.__DRAWING_REVISION_PREVIEW_EXPAND_BOUND) {
            window.__DRAWING_REVISION_PREVIEW_EXPAND_BOUND = true;
            document.getElementById('drawing-revision-preview-expand')?.addEventListener('click', function () {
              const orderId = typeof __currentRevisionOrderId !== 'undefined' ? __currentRevisionOrderId : null;
              const key = this.dataset.focusKey || document.getElementById('drawing-revision-target-key')?.value || '';
              if (orderId) openDrawingRevisionViewer(orderId, key);
            });
          }
}

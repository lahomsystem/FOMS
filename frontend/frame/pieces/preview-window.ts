/** 붙임 파일 하나를 미리 보기 창에 띄운다. 사진 · 영상 · 그 밖의 파일마다 모양이 다르다. */
import { ask } from '../../shell/hub';
import { html, setHtml, type Html } from '../../shell/html';
import { openBigPhotos, showModal } from '../../shell/shared-scripts';
import { usesBigViewer, type Photo } from './big-viewer';
import type { bindModalZoomReset } from './preview-modal';
import type { ZoomOptions } from './preview-zoom';

const BODY_ID = 'erp-attachment-preview-body';

export interface PreviewRequest {
  viewUrl?: string | null;
  downloadUrl?: string | null;
  filename?: string | null;
  fileType?: string | null;
  /** false 일 때만 지우기 단추를 보여 준다. */
  readOnly?: boolean;
}

const videoMarkup = ({ view_url, filename }: Photo): Html => html`
  <div class="ratio ratio-16x9 bg-dark rounded" style="overflow:hidden;">
    <video src="${view_url}" controls autoplay style="width:100%;height:100%;"></video>
  </div>
  <div class="small text-muted mt-2">${filename}</div>`;

const fileMarkup = ({ download_url, filename }: Photo): Html => html`
  <div class="d-flex flex-column align-items-center justify-content-center text-center p-4" style="min-height:280px;">
    <i class="fas fa-file-alt text-secondary mb-3" style="font-size:3rem;"></i>
    <div class="fw-semibold mb-2">${filename || '파일'}</div>
    <div class="small text-muted mb-3">문서 파일은 미리보기를 지원하지 않습니다.</div>
    <a class="btn btn-primary" href="${download_url}" target="_blank" rel="noopener"><i class="fas fa-download"></i> 다운로드</a>
  </div>`;

const imageMarkup = ({ view_url, filename }: Photo): Html => html`
  <img src="${view_url}" alt="${filename}" class="img-fluid rounded erp-attachment-preview-img" draggable="false">
  <div class="small text-muted mt-2 erp-attachment-preview-caption">${filename}</div>`;

function hide(id: string, hidden: boolean): void {
  document.getElementById(id)?.classList.toggle('d-none', hidden);
}

function syncFooterActions(readOnly: boolean): void {
  hide('erp-attachment-preview-delete', readOnly);
  hide('erp-attachment-preview-unlink', true);
  hide('erp-attachment-preview-item-select', true);
}

/** 확대 스크립트는 따로 실린다. 아직 없으면 확대 없이 보여 준다. */
function bindBodyZoom(body: HTMLElement, modal: HTMLElement, photo: Photo): void {
  ask<typeof bindModalZoomReset>('fomsBindAttachmentPreviewModalZoomReset')?.(modal, BODY_ID, {});
  const file = { ...photo, filename: photo.filename || '이미지' };
  ask<(body: HTMLElement, options: ZoomOptions) => void>('fomsBindAttachmentPreviewImageZoom')?.(body, {
    fullscreen: () => ({ files: [file], index: 0, modalEl: modal }),
  });
}

function fill(body: HTMLElement, modal: HTMLElement, fileType: string, file: Photo): void {
  if (fileType === 'video') setHtml(body, videoMarkup(file));
  else if (fileType === 'file') setHtml(body, fileMarkup(file));
  else {
    setHtml(body, imageMarkup(file));
    bindBodyZoom(body, modal, file);
  }
}

function readRequest({ viewUrl, downloadUrl, filename }: PreviewRequest): Photo {
  const address = (viewUrl || '').trim();
  return { view_url: address, download_url: (downloadUrl || address).trim(), filename: filename || '' };
}

/** 창이나 주소가 없어 열지 못했으면 false 를 돌려준다. */
export function openErpAttachmentPreviewModal(given?: PreviewRequest | null): boolean {
  const request = given ?? {};
  const modal = document.getElementById('erpAttachmentPreviewModal');
  const body = document.getElementById(BODY_ID);
  const download = document.getElementById('erp-attachment-preview-download') as HTMLAnchorElement | null;
  const file = readRequest(request);
  if (!modal || !body || !download || !file.view_url) return false;

  const fileType = String(request.fileType || 'image').toLowerCase();
  const readOnly = request.readOnly !== false;
  if (fileType !== 'video' && fileType !== 'file' && readOnly && usesBigViewer()) {
    openBigPhotos([file], 0);
    return true;
  }
  download.href = file.download_url;
  download.classList.toggle('d-none', !file.download_url || file.download_url === '#');
  syncFooterActions(readOnly);
  fill(body, modal, fileType, file);
  showModal(modal);
  return true;
}

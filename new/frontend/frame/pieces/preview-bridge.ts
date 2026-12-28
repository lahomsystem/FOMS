/** 옛 이름으로 붙임 파일을 열어 달라고 하는 화면을 공용 미리 보기 창에 이어 준다. */
import { ask, offer } from '../../shell/hub';
import { openBigPhotos } from '../../shell/shared-scripts';
import { usesBigViewer } from './big-viewer';
import type { PreviewRequest } from './preview-window';

const MEDIA_NAME = /\.(jpg|jpeg|png|gif|webp|bmp|svg|heic|heif|mp4|webm|ogg)(\?|$)/;
const forOldScripts = { forOldScripts: true };

interface AttachmentRecord {
  id?: number | string;
  view_url?: string;
  download_url?: string;
  filename?: string;
  file_type?: string;
  storage_key?: string;
  key?: string;
}

type OpenPreview = (request: PreviewRequest) => boolean;

function openAttachmentPreviewModal(_id: unknown, viewUrl: string, downloadUrl: string, filename: string, fileType: string): void {
  const openWindow = ask<OpenPreview>('fomsOpenErpAttachmentPreviewModal');
  if (openWindow?.({ viewUrl, downloadUrl, filename, fileType, readOnly: true })) return;
  if (window.GlobalImageViewer) {
    const file = { view_url: viewUrl, download_url: downloadUrl, filename, file_type: fileType };
    openBigPhotos([file], 0);
    return;
  }
  console.error('Attachment preview unavailable: modal helper and GlobalImageViewer missing');
  window.alert('이미지 뷰어를 불러올 수 없습니다.');
}

function isViewerRecord(record: AttachmentRecord | null | undefined): record is AttachmentRecord {
  if (!record) return false;
  const type = String(record.file_type || '').toLowerCase();
  return type === 'image' || type === 'video' || MEDIA_NAME.test(String(record.view_url || record.filename || '').toLowerCase());
}

/** 누른 파일이 목록에서 몇 번째인지. 목록을 새로 받아 같은 것이 없으면 번호로, 그다음은 주소로 찾는다. */
function placeOf(record: AttachmentRecord, photos: AttachmentRecord[], sameNumber: AttachmentRecord | null | undefined): number {
  if (photos.includes(record)) return photos.indexOf(record);
  if (sameNumber && photos.includes(sameNumber)) return photos.indexOf(sameNumber);
  return photos.findIndex((photo) => String(photo.view_url || '') === String(record.view_url || ''));
}

/** 옆으로 밀어 넘길 수 있게 목록째 연다. 넘길 것이 없으면 false 를 돌려준다. */
function openWholeList(record: AttachmentRecord, list: unknown, index?: number): boolean {
  if (!Array.isArray(list) || !isViewerRecord(record) || !usesBigViewer()) return false;
  const records = list as (AttachmentRecord | null)[];
  const photos = records.filter(isViewerRecord);
  const place = placeOf(record, photos, typeof index === 'number' ? records[index] : null);
  if (photos.length < 2 || place < 0) return false;
  openBigPhotos(photos.map((photo) => ({
    view_url: photo.view_url || '',
    download_url: photo.download_url || photo.view_url || '',
    filename: photo.filename || '이미지',
    key: photo.storage_key || photo.key || '',
  })), place);
  return true;
}

function openAttachmentPreviewFromRecord(record: AttachmentRecord | null, list?: unknown, index?: number): void {
  if (!record || openWholeList(record, list, index)) return;
  const viewUrl = record.view_url || '';
  openAttachmentPreviewModal(record.id || 0, viewUrl, record.download_url || viewUrl, record.filename || '', record.file_type || 'image');
}

offer('openAttachmentPreviewModal', openAttachmentPreviewModal, forOldScripts);
offer('fomsOpenAttachmentPreviewFromRecord', openAttachmentPreviewFromRecord, forOldScripts);

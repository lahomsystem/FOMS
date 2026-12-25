/** 사진 창에 갈래별 사진을 그리고, 크게 보거나 지운다. */
import { html, NOTHING, setHtml, type Html } from '../shell/html';
import { offer } from '../shell/hub';

import { imageViewer } from './outside';
import { messageOf, showFeedback } from './state';

interface Attachment {
  id?: number | string;
  category?: string;
  filename?: string;
  file_type?: string;
  mid_url?: string;
  thumbnail_view_url?: string;
  view_url?: string;
  download_url?: string;
  can_delete?: boolean;
}

type Category = 'measurement' | 'drawing' | 'construction' | 'as' | 'production';

const CATEGORIES: Record<Category, { label: string; icon: string }> = {
  measurement: { label: '실측', icon: 'fa-ruler-combined' },
  drawing: { label: '도면', icon: 'fa-drafting-compass' },
  construction: { label: '시공', icon: 'fa-hammer' },
  as: { label: 'AS', icon: 'fa-wrench' },
  production: { label: '생산', icon: 'fa-pen-nib' },
};
const TABS: Category[] = ['measurement', 'drawing', 'construction', 'as', 'production'];

/** 창을 열었을 때 먼저 보여 줄 갈래. 앞에서부터 사진이 있는 것을 고른다. */
const FIRST_LOOK: Category[] = ['as', 'measurement', 'drawing', 'construction'];

const noAttachments = (): Record<Category, Attachment[]> =>
  ({ measurement: [], drawing: [], construction: [], as: [], production: [] });

let byCategory = noAttachments();
let active: Category = 'measurement';

/** 사진 창이 보여 주는 주문. */
export let modalOrderId = '';

export function setModalOrder(orderId: string): void {
  modalOrderId = orderId;
}

const galleryBox = () => document.getElementById('erp-attachments-category-gallery');

/** 모르는 갈래는 실측으로 본다. */
function categoryOf(value: unknown): Category {
  const name = String(value || '').trim().toLowerCase();
  return TABS.find((category) => category === name) ?? 'measurement';
}

function tabButton(category: Category): Html {
  const { label, icon } = CATEGORIES[category];
  const isActive = category === active;
  return html`<button type="button" class="btn btn-sm ${isActive ? 'btn-primary' : 'btn-outline-primary'}"
    onclick="window.selectAttachmentCategoryAs && window.selectAttachmentCategoryAs('${category}')">
    <i class="fas ${icon}"></i> ${label} <span class="badge ${isActive ? 'bg-light text-dark' : 'bg-primary text-white'} ms-1">${byCategory[category].length}</span>
  </button>`;
}

/** 생산 탭은 생산 그림이 있을 때만 나온다. */
function drawTabs(): void {
  const box = document.getElementById('erp-attachments-category-tabs');
  const shown = TABS.filter((category) => category !== 'production' || byCategory.production.length > 0);
  if (box) setHtml(box, html`${shown.map(tabButton)}`);
}

const openCall = (index: number): Html =>
  html`window.openAttachmentFromCategoryAs && window.openAttachmentFromCategoryAs('${active}', ${index})`;

function media(item: Attachment, index: number): Html {
  const type = (item.file_type || 'file').toLowerCase();
  if (type === 'video') {
    return html`<div class="ratio ratio-16x9 bg-dark rounded" style="overflow:hidden;">
      <video src="${item.view_url || '#'}" controls preload="metadata" style="width:100%;height:100%;"></video>
    </div>`;
  }
  if (type === 'image') {
    return html`<img src="${item.mid_url || item.thumbnail_view_url || item.view_url || '#'}" alt="${item.filename}" class="img-fluid rounded"
      style="max-height: 180px; object-fit: contain; width:100%; cursor: zoom-in; background:#fff; padding:4px;"
      onclick="${openCall(index)}">`;
  }
  return html`<div class="border rounded d-flex flex-column align-items-center justify-content-center bg-light" style="height: 180px;">
    <i class="fas fa-file-alt text-secondary mb-2" style="font-size: 2rem;"></i>
    <div class="small text-muted text-center px-2">문서 파일</div>
  </div>`;
}

const deleteButton = (item: Attachment, index: number): Html => html`<button type="button" class="btn btn-outline-danger" title="삭제"
  onclick="window.deleteAttachmentFromCategoryAs && window.deleteAttachmentFromCategoryAs('${active}', ${index}, '${item.id ? String(item.id) : ''}')">
  <i class="fas fa-trash"></i></button>`;

function card(item: Attachment, index: number): Html {
  return html`<div class="col-md-4 col-sm-6 col-12">
    <div class="card h-100">
      <div class="card-body p-2">${media(item, index)}
        <div class="d-flex justify-content-between align-items-center mt-2">
          <div class="small text-truncate" title="${item.filename}" style="max-width: 70%;">${item.filename}</div>
          <div class="btn-group btn-group-sm">
            <button type="button" class="btn btn-outline-secondary" title="미리보기" onclick="${openCall(index)}">
              <i class="fas fa-eye"></i></button>
            <a class="btn btn-outline-primary" href="${item.download_url || '#'}" title="다운로드" target="_blank" rel="noopener"><i class="fas fa-download"></i></a>
            ${item.can_delete === true ? deleteButton(item, index) : NOTHING}
          </div>
        </div>
      </div>
    </div>
  </div>`;
}

const emptyNote = (text: string): Html =>
  html`<div class="col-12"><div class="text-muted small p-3 border rounded bg-light">${text}</div></div>`;

function drawGallery(): void {
  const box = galleryBox();
  if (!box) return;
  const list = byCategory[active];
  setHtml(box, list.length
    ? html`${list.map(card)}`
    : emptyNote(`${CATEGORIES[active].label} 카테고리에 첨부 파일이 없습니다.`));
}

function selectCategory(category: unknown): void {
  active = categoryOf(category);
  drawTabs();
  drawGallery();
}

function openLarge(category: unknown, index: number): void {
  const key = categoryOf(category);
  const list = byCategory[key];
  if (!list.length) return;
  active = key;
  if (index < 0 || index >= list.length) return;
  const viewer = imageViewer();
  if (viewer) viewer.open(list, index);
  else showFeedback('이미지 뷰어를 불러올 수 없습니다.', true);
}

async function sendDelete(id: number | string): Promise<void> {
  const url = `/api/orders/${encodeURIComponent(modalOrderId)}/attachments/${encodeURIComponent(id)}`;
  try {
    const res = await fetch(url, { method: 'DELETE' });
    const data = await res.json() as { success?: boolean; message?: string } | null;
    if (!res.ok || !data?.success) {
      showFeedback(data?.message || '첨부 파일 삭제에 실패했습니다.', true);
      return;
    }
    await refreshAttachments();
    showFeedback('첨부 파일을 삭제했습니다.');
  } catch (error) {
    showFeedback(messageOf(error) || '첨부 파일 삭제 중 오류가 발생했습니다.', true);
  }
}

async function deleteOne(category: unknown, index: number, attachmentId: string): Promise<void> {
  const attachment = byCategory[categoryOf(category)][index];
  const id = attachmentId || attachment?.id;
  if (!modalOrderId || !id) {
    showFeedback('삭제할 첨부 파일을 찾을 수 없습니다.', true);
    return;
  }
  if (attachment?.can_delete !== true) {
    showFeedback('첨부파일 삭제 권한이 없습니다.', true);
    return;
  }
  if (confirm('첨부 파일을 삭제하시겠습니까?')) await sendDelete(id);
}

/** 창이 보여 주는 주문의 사진을 다시 받아 그린다. */
export async function refreshAttachments(): Promise<void> {
  const box = galleryBox();
  if (!modalOrderId || !box) return;
  try {
    const res = await fetch(`/api/orders/${modalOrderId}/attachments`);
    const data = await res.json() as { attachments?: Attachment[] } | null;
    const received = data?.attachments || [];
    byCategory = noAttachments();
    received.forEach((item) => {
      const category = categoryOf(item.category);
      byCategory[category].push({ ...item, category });
    });
    selectCategory(FIRST_LOOK.find((category) => byCategory[category].length > 0));
    if (!received.length) setHtml(box, emptyNote('등록된 첨부 파일이 없습니다.'));
  } catch {
    setHtml(box, html`<div class="col-12 text-center py-3 text-danger">불러오기에 실패했습니다.</div>`);
  }
}

/** 그린 단추의 `onclick` 이 부르는 이름들. */
export function offerGalleryActions(): void {
  offer('selectAttachmentCategoryAs', selectCategory, { forOldScripts: true });
  offer('openAttachmentFromCategoryAs', openLarge, { forOldScripts: true });
  offer('deleteAttachmentFromCategoryAs', deleteOne, { forOldScripts: true });
}

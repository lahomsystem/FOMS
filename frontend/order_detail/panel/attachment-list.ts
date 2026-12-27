/** 첨부 창에 종류별로 묶어 보여 준다. */
import { html, NOTHING, setHtml, type Html } from '../../shell/html';
import { ask, offer } from '../../shell/hub';
import { attachmentsShowSupersededOnPage, orderAttachmentsCurrentFirst } from './attachments';
import { showErpToast } from './core';
import { htmlAsWritten } from './html-as-written';
import type { Attachment, AttachmentsByOrder, DrawingFile, ImageViewer, OrderId } from './types';

const CATEGORIES = ['measurement', 'drawing', 'construction', 'as', 'production'] as const;
type Category = (typeof CATEGORIES)[number];

export const attachmentsCache: AttachmentsByOrder = {};
export const attachmentsCacheAt: Record<OrderId, number> = {};
export const orderDetailLoadGen: Record<OrderId, number> = {};
export const drawingCurrentFilesByOrder: Record<OrderId, DrawingFile[]> = {};

type PageWithCaches = Window & {
  __attachmentsCache?: AttachmentsByOrder;
  __attachmentsCacheAt?: Record<OrderId, number>;
};

/**
 * 받아 둔 첨부 목록. 시공 화면을 다녀오면 그 화면이 같은 이름에 제 목록을 걸어 두고, 상세를 여는 옛 스크립트도 거기에 담는다.
 * 그래서 처음 만든 것이 아니라 지금 window 에 걸린 것을 읽는다.
 */
export const attachmentsCacheInUse = (): AttachmentsByOrder => (window as PageWithCaches).__attachmentsCache ?? attachmentsCache;
export const attachmentsCacheAtInUse = (): Record<OrderId, number> => (window as PageWithCaches).__attachmentsCacheAt ?? attachmentsCacheAt;

interface Runtime {
  cache: AttachmentsByOrder;
  cacheAt: Record<OrderId, number>;
  loadGen: Record<OrderId, number>;
  containerPrefix: string;
}

/** 첨부를 올리거나 지운 뒤에 부른다. 받아 둔 것을 비워 다음에 상세를 펼칠 때 새 목록을 받게 한다. */
export function invalidateOrderDetailAttachments(orderId: OrderId): void {
  if (!orderId) return;
  const runtime: Runtime = {
    cache: attachmentsCacheInUse(),
    cacheAt: attachmentsCacheAtInUse(),
    loadGen: orderDetailLoadGen,
    containerPrefix: 'order-detail-content-',
  };
  const invalidate = ask<(id: OrderId, runtime: Runtime) => void>('invalidateOrderDetailRuntimeState');
  if (typeof invalidate === 'function') {
    invalidate(orderId, runtime);
    return;
  }
  delete runtime.cache[orderId];
  delete runtime.cacheAt[orderId];
  delete runtime.loadGen[orderId];
  const c = document.getElementById(runtime.containerPrefix + orderId);
  if (!c) return;
  for (const name of ['loaded', 'shellLoaded', 'attachPhase', 'attachError', 'itemCount']) delete c.dataset[name];
}

const emptyCategories = (): Record<Category, Attachment[]> => ({ measurement: [], drawing: [], construction: [], as: [], production: [] });

let __currentAttachmentList: Attachment[] = [];
let __activeAttachmentCategory: Category = 'measurement';
let __attachmentsByCategory = emptyCategories();

const ATTACHMENT_CATEGORY_META: Record<Category, { label: string; icon: string }> = {
  measurement: { label: '실측', icon: 'fa-ruler-combined' },
  drawing: { label: '도면', icon: 'fa-drafting-compass' },
  construction: { label: '시공', icon: 'fa-hammer' },
  as: { label: 'AS', icon: 'fa-wrench' },
  // 생산에서 도면에 펜으로 적은 그림. 그림이 있을 때만 탭이 생긴다.
  production: { label: '생산', icon: 'fa-pen-nib' },
};

/** 모르는 종류는 실측으로 본다. */
function normalizeAttachmentCategory(category: string | null | undefined): Category {
  const c = String(category || '').trim().toLowerCase();
  return CATEGORIES.find((one) => one === c) ?? 'measurement';
}

function getAttachmentCategoryLabel(category: Category): string {
  return ATTACHMENT_CATEGORY_META[category].label;
}

function renderAttachmentCategoryTabs(): void {
  const tabsEl = document.getElementById('erp-attachments-category-tabs');
  if (!tabsEl) return;
  const keys = CATEGORIES.filter((key) => key !== 'production' || __attachmentsByCategory.production.length);
  setHtml(tabsEl, html`${keys.map((key) => {
    const meta = ATTACHMENT_CATEGORY_META[key];
    // 교체된 옛 도면은 세지 않는다. 그래야 목록에 보이는 첨부 수와 같다.
    const count = __attachmentsByCategory[key].filter((a) => !a.is_superseded).length;
    const isActive = key === __activeAttachmentCategory;
    const activeCls = isActive ? 'btn-primary' : 'btn-outline-primary';
    return htmlAsWritten`
              <button type="button" class="btn btn-sm ${activeCls}" onclick="selectAttachmentCategory('${key}')">
                <i class="fas ${meta.icon}"></i> ${meta.label}
                <span class="badge ${isActive ? 'bg-light text-dark' : 'bg-primary text-white'} ms-1">${count}</span>
              </button>
            `;
  })}`);
}

function mediaHtml(a: Attachment, name: string, index: number): Html {
  if (a.file_type === 'video') {
    const viewUrl = a.view_url || '#';
    return htmlAsWritten`<div class="ratio ratio-16x9 bg-dark rounded" style="overflow:hidden;">
                  <video src="${viewUrl}" controls preload="metadata" style="width:100%;height:100%;"></video>
                </div>`;
  }
  if (a.file_type === 'image') {
    // 카드에는 중간 크기 그림을 쓰고, 누르면 원래 그림을 연다.
    const thumb = a.mid_url || a.thumbnail_view_url || a.view_url || '#';
    return htmlAsWritten`<img src="${thumb}" alt="${name}" class="img-fluid rounded"
                    style="max-height: 180px; object-fit: contain; width:100%; cursor: zoom-in; background:#fff; padding:4px;"
                    onclick="openAttachmentFromCategory('${__activeAttachmentCategory}', ${index})">`;
  }
  return htmlAsWritten`<div class="border rounded d-flex flex-column align-items-center justify-content-center bg-light"
                    style="height: 180px;">
                    <i class="fas fa-file-alt text-secondary mb-2" style="font-size: 2rem;"></i>
                    <div class="small text-muted text-center px-2">문서 파일</div>
                   </div>`;
}

function cardHtml(a: Attachment, index: number): Html {
  const name = a.filename || '';
  const downloadUrl = a.download_url || '#';
  const supersededCls = a.is_superseded ? ' erp-attachment-card--superseded' : '';
  const supersededBadge = a.is_superseded
    ? html`<span class="erp-attachment-superseded-badge" title="새 도면으로 교체된 옛 도면입니다">교체됨</span>`
    : NOTHING;
  return htmlAsWritten`
              <div class="col-md-4 col-sm-6 col-12">
                <div class="card h-100${supersededCls}">
                  <div class="card-body p-2">
                    ${supersededBadge}
                    ${mediaHtml(a, name, index)}
                    <div class="d-flex justify-content-between align-items-center mt-2">
                      <div class="small text-truncate" title="${name}" style="max-width: 70%;">${name}</div>
                      <div class="btn-group btn-group-sm">
                        <button class="btn btn-outline-secondary" type="button" title="미리보기"
                          onclick="openAttachmentFromCategory('${__activeAttachmentCategory}', ${index})">
                          <i class="fas fa-eye"></i>
                        </button>
                        <a class="btn btn-outline-primary" href="${downloadUrl}" title="다운로드" target="_blank" rel="noopener">
                          <i class="fas fa-download"></i>
                        </a>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            `;
}

function renderAttachmentCategoryGallery(): void {
  const galleryEl = document.getElementById('erp-attachments-category-gallery');
  if (!galleryEl) return;
  const list = __attachmentsByCategory[__activeAttachmentCategory];
  setHtml(galleryEl, list.length ? html`${list.map(cardHtml)}` : htmlAsWritten`
              <div class="col-12">
                <div class="text-muted small p-3 border rounded bg-light">
                  ${getAttachmentCategoryLabel(__activeAttachmentCategory)} 카테고리에 첨부 파일이 없습니다.
                </div>
              </div>
            `);
}

export function selectAttachmentCategory(category: string): void {
  __activeAttachmentCategory = normalizeAttachmentCategory(category);
  renderAttachmentCategoryTabs();
  renderAttachmentCategoryGallery();
}

/** 크게 보는 창에는 '교체됨' 표시가 없다. 모르고 옛 도면으로 넘어가지 않게 누른 것과 같은 무리만 넘겨 보게 한다. */
export function openAttachmentFromCategory(category: string, index: number): void {
  const key = normalizeAttachmentCategory(category);
  const all = __attachmentsByCategory[key];
  if (!all.length) return;
  const clicked = all[index];
  const superseded = !!clicked?.is_superseded;
  const list = all.filter((a) => !!a.is_superseded === superseded);
  __activeAttachmentCategory = key;
  __currentAttachmentList = list;
  showAttachmentAtIndex(clicked ? list.indexOf(clicked) : 0);
}

/** 받아 둔 목록에는 교체된 옛 도면이 없으므로, 옛 도면도 보여 주는 주문 대시보드에서는 늘 새로 받는다. */
async function loadAttachments(orderId: OrderId): Promise<Attachment[]> {
  const showSuperseded = attachmentsShowSupersededOnPage();
  const kept = attachmentsCacheInUse()[orderId];
  if (!showSuperseded && kept) return kept;
  const url = showSuperseded
    ? `/api/orders/${orderId}/attachments?include_superseded=1`
    : `/api/orders/${orderId}/attachments`;
  const res = await fetch(url);
  const data: { success?: boolean; message?: string; attachments?: Attachment[] } | null = await res.json();
  if (!data?.success) throw new Error(data?.message || '첨부 목록 조회 실패');
  const list = orderAttachmentsCurrentFirst(data.attachments || []);
  attachmentsCacheInUse()[orderId] = list.filter((a) => !a.is_superseded);
  attachmentsCacheAtInUse()[orderId] = Date.now();
  return list;
}

function splitByCategory(list: Attachment[]): Record<Category, Attachment[]> {
  const split = emptyCategories();
  list.forEach((a) => {
    const category = normalizeAttachmentCategory(a.category);
    split[category].push({ ...a, category });
  });
  return split;
}

/** 열려던 종류가 비어 있으면 첨부가 있는 종류를 찾는다. 생산 그림만 있으면 열려던 종류를 빈 채로 보인다. */
function categoryToShow(wanted: string): Category {
  const category = normalizeAttachmentCategory(wanted);
  if (__attachmentsByCategory[category].length) return category;
  const order: Category[] = ['drawing', 'measurement', 'construction', 'as'];
  return order.find((one) => __attachmentsByCategory[one].length) ?? category;
}

function showAttachmentsModal(): void {
  const modalEl = document.getElementById('erpAttachmentsCategoryModal');
  if (!modalEl) return;
  const Modal = window.bootstrap?.Modal;
  if (!Modal?.getOrCreateInstance) throw new Error('창을 띄우는 스크립트가 없습니다.');
  Modal.getOrCreateInstance(modalEl).show();
}

/** 첨부 창의 단추가 부르는 이름. 시공 화면도 같은 이름을 쓴다. */
export function offerAttachmentNames(): void {
  offer('selectAttachmentCategory', selectAttachmentCategory, { forOldScripts: true });
  offer('openAttachmentFromCategory', openAttachmentFromCategory, { forOldScripts: true });
  offer('openAttachmentsPreview', openAttachmentsPreview, { forOldScripts: true });
}

/** 주문의 첨부를 창에 모아 보여 준다. */
export async function openAttachmentsPreview(orderId: OrderId, initialCategory = 'measurement'): Promise<void> {
  try {
    const list = await loadAttachments(orderId);
    if (!list.length) {
      showErpToast('첨부 파일이 없습니다.', 'info');
      return;
    }
    __attachmentsByCategory = splitByCategory(list);
    __activeAttachmentCategory = categoryToShow(initialCategory);
    // 시공 화면을 다녀왔으면 단추가 그 화면의 함수를 부르게 되어 있다. 이 창의 단추는 이 창의 것을 불러야 한다.
    offerAttachmentNames();
    renderAttachmentCategoryTabs();
    renderAttachmentCategoryGallery();
    showAttachmentsModal();
  } catch (err) {
    console.error('첨부 파일 로드 실패:', err);
    showErpToast('첨부 파일을 불러올 수 없습니다.', 'error');
  }
}

function showAttachmentAtIndex(index: number): void {
  if (index < 0 || index >= __currentAttachmentList.length) return;
  const viewer = ask<ImageViewer>('GlobalImageViewer');
  if (!viewer) {
    console.error('GlobalImageViewer not found');
    showErpToast('이미지 뷰어를 불러올 수 없습니다.', 'error');
    return;
  }
  viewer.open(__currentAttachmentList, index);
}

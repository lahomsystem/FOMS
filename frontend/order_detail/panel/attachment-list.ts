/** 상세에 보일 첨부를 종류별로 묶는다. */
import { attachmentsShowSupersededOnPage, orderAttachmentsCurrentFirst } from './attachments';
import { showErpToast } from './core';

const __selectedOrderId = null;
export const __attachmentsCache = {};
export const __attachmentsCacheAt = {};
export const __orderDetailLoadGen = {};

/**
 * 주문 상세의 첨부 캐시와 셸/첨부 상태 플래그를 모두 초기화한다.
 * 첨부 업로드/삭제가 성공한 직후 호출하면, 다음 상세 펼침 시 최신 목록을 다시 받아온다.
 */
export function invalidateOrderDetailAttachments(orderId) {
  if (!orderId) return;
  if (typeof window.invalidateOrderDetailRuntimeState === 'function') {
    window.invalidateOrderDetailRuntimeState(orderId, {
      cache: __attachmentsCache,
      cacheAt: __attachmentsCacheAt,
      loadGen: __orderDetailLoadGen,
      containerPrefix: 'order-detail-content-'
    });
    return;
  }
  delete __attachmentsCache[orderId];
  delete __attachmentsCacheAt[orderId];
  delete __orderDetailLoadGen[orderId];
  const c = document.getElementById('order-detail-content-' + orderId);
  if (c) {
    delete c.dataset.loaded;
    delete c.dataset.shellLoaded;
    delete c.dataset.attachPhase;
    delete c.dataset.attachError;
    delete c.dataset.itemCount;
  }
}

let __currentAttachmentList = [];
var __currentAttachmentIndex = 0;
export const __drawingCurrentFilesByOrder = {};
let __activeAttachmentCategory = 'measurement';
var __attachmentsByCategory = {
  measurement: [],
  drawing: [],
  construction: [],
  as: []
};

const ATTACHMENT_CATEGORY_META = {
  measurement: { label: '실측', icon: 'fa-ruler-combined' },
  drawing: { label: '도면', icon: 'fa-drafting-compass' },
  construction: { label: '시공', icon: 'fa-hammer' },
  as: { label: 'AS', icon: 'fa-wrench' },
  // 생산 도면 펜 기록(설계서 2026-11-28 §5) — 그림이 있을 때만 탭이 생긴다(없으면 탭 넷 그대로)
  production: { label: '생산', icon: 'fa-pen-nib' }
};

function normalizeAttachmentCategory(category) {
  const c = String(category || '').trim().toLowerCase();
  if (c === 'drawing' || c === 'construction' || c === 'as' || c === 'production') return c;
  return 'measurement';
}

function getAttachmentCategoryLabel(category) {
  const key = normalizeAttachmentCategory(category);
  return (ATTACHMENT_CATEGORY_META[key] || ATTACHMENT_CATEGORY_META.measurement).label;
}

function renderAttachmentCategoryTabs() {
  const tabsEl = document.getElementById('erp-attachments-category-tabs');
  if (!tabsEl) return;
  const keys = ['measurement', 'drawing', 'construction', 'as', 'production']
    .filter((key) => key !== 'production' || (__attachmentsByCategory.production || []).length);
  tabsEl.innerHTML = keys.map((key) => {
    const meta = ATTACHMENT_CATEGORY_META[key];
    // 교체된 옛 도면('교체됨')은 개수에 넣지 않는다 — 목록 📎N 과 같은 수(R3·R4).
    const count = (__attachmentsByCategory[key] || []).filter((a) => !a.is_superseded).length;
    const isActive = key === __activeAttachmentCategory;
    const activeCls = isActive ? 'btn-primary' : 'btn-outline-primary';
    return `
              <button type="button" class="btn btn-sm ${activeCls}" onclick="selectAttachmentCategory('${key}')">
                <i class="fas ${meta.icon}"></i> ${meta.label}
                <span class="badge ${isActive ? 'bg-light text-dark' : 'bg-primary text-white'} ms-1">${count}</span>
              </button>
            `;
  }).join('');
}

function renderAttachmentCategoryGallery() {
  const galleryEl = document.getElementById('erp-attachments-category-gallery');
  if (!galleryEl) return;
  const list = __attachmentsByCategory[__activeAttachmentCategory] || [];
  if (!list.length) {
    galleryEl.innerHTML = `
              <div class="col-12">
                <div class="text-muted small p-3 border rounded bg-light">
                  ${getAttachmentCategoryLabel(__activeAttachmentCategory)} 카테고리에 첨부 파일이 없습니다.
                </div>
              </div>
            `;
    return;
  }

  galleryEl.innerHTML = list.map((a, index) => {
    const name = window.escapeHtml(a.filename || '');
    const type = a.file_type || 'file';
    // 카드 칸(높이 180 · col-md-4) = 640 중간 크기 그림(mid_url, SPEC 2026-11-20-mid-size-image). 누르면 view_url 원본.
    const thumb = a.mid_url || a.thumbnail_view_url || a.view_url || '#';
    const viewUrl = a.view_url || '#';
    const downloadUrl = a.download_url || '#';
    const supersededCls = a.is_superseded ? ' erp-attachment-card--superseded' : '';
    const supersededBadge = a.is_superseded
      ? '<span class="erp-attachment-superseded-badge" title="새 도면으로 교체된 옛 도면입니다">교체됨</span>'
      : '';

    const mediaHtml = (type === 'video')
      ? `<div class="ratio ratio-16x9 bg-dark rounded" style="overflow:hidden;">
                  <video src="${viewUrl}" controls preload="metadata" style="width:100%;height:100%;"></video>
                </div>`
      : (type === 'image')
        ? `<img src="${thumb}" alt="${name}" class="img-fluid rounded"
                    style="max-height: 180px; object-fit: contain; width:100%; cursor: zoom-in; background:#fff; padding:4px;"
                    onclick="openAttachmentFromCategory('${__activeAttachmentCategory}', ${index})">`
        : `<div class="border rounded d-flex flex-column align-items-center justify-content-center bg-light"
                    style="height: 180px;">
                    <i class="fas fa-file-alt text-secondary mb-2" style="font-size: 2rem;"></i>
                    <div class="small text-muted text-center px-2">문서 파일</div>
                   </div>`;

    return `
              <div class="col-md-4 col-sm-6 col-12">
                <div class="card h-100${supersededCls}">
                  <div class="card-body p-2">
                    ${supersededBadge}
                    ${mediaHtml}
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
  }).join('');
}

export function selectAttachmentCategory(category) {
  __activeAttachmentCategory = normalizeAttachmentCategory(category);
  renderAttachmentCategoryTabs();
  renderAttachmentCategoryGallery();
}

export function openAttachmentFromCategory(category, index) {
  const key = normalizeAttachmentCategory(category);
  const all = __attachmentsByCategory[key] || [];
  if (!all.length) return;
  // 전체화면 뷰어에는 '교체됨' 표시가 없다 — 누른 첨부와 같은 무리(현재 / 교체된 옛 도면)만
  // 넘김 목록에 담아, 표시 없이 옛 도면으로 넘어가지 않게 한다(R4).
  const clicked = all[index];
  const superseded = !!(clicked && clicked.is_superseded);
  const list = all.filter((a) => !!(a && a.is_superseded) === superseded);
  __activeAttachmentCategory = key;
  __currentAttachmentList = list;
  showAttachmentAtIndex(Math.max(0, list.indexOf(clicked)));
}

// 주문의 첨부 파일 미리보기 (첨부 배지 클릭 시) - 좌우 네비게이션 지원
export async function openAttachmentsPreview(orderId, initialCategory = 'measurement') {
  try {
    // 주문 대시보드 첨부 창은 교체된 옛 도면도 '교체됨' 으로 보여 준다(R4 — include_superseded).
    // 켜는 쪽은 페이지다(루트 data-attachments-show-superseded="1"). 생산·시공 대시보드에도 이
    // 번들이 실려 이 전역 함수가 그쪽 함수를 덮어쓰므로, 표시가 없으면 지금처럼 숨긴다.
    // 공용 캐시(__attachmentsCache)는 상세 펼침·생산·시공과 같은 "옛 도면 뺀" 목록이다.
    const showSuperseded = attachmentsShowSupersededOnPage();
    let aList = (!showSuperseded && __attachmentsCache[orderId]) || null;
    if (!aList) {
      const url = showSuperseded
        ? `/api/orders/${orderId}/attachments?include_superseded=1`
        : `/api/orders/${orderId}/attachments`;
      const res = await fetch(url);
      const data = await res.json();
      if (!data || !data.success) throw new Error((data && data.message) || '첨부 목록 조회 실패');
      aList = orderAttachmentsCurrentFirst(data.attachments || []);
      __attachmentsCache[orderId] = aList.filter((a) => !a.is_superseded);
      __attachmentsCacheAt[orderId] = Date.now();
    }

    if (aList.length > 0) {
      __attachmentsByCategory = { measurement: [], drawing: [], construction: [], as: [] };
      aList.forEach((a) => {
        const key = normalizeAttachmentCategory(a.category);
        const normalized = Object.assign({}, a, { category: key });
        if (!__attachmentsByCategory[key]) __attachmentsByCategory[key] = [];
        __attachmentsByCategory[key].push(normalized);
      });

      let targetCategory = normalizeAttachmentCategory(initialCategory);
      const targetList = __attachmentsByCategory[targetCategory] || [];
      if (!targetList.length) {
        if (__attachmentsByCategory.drawing.length) targetCategory = 'drawing';
        else if (__attachmentsByCategory.measurement.length) targetCategory = 'measurement';
        else if (__attachmentsByCategory.construction.length) targetCategory = 'construction';
        else if (__attachmentsByCategory.as && __attachmentsByCategory.as.length) targetCategory = 'as';
      }
      __activeAttachmentCategory = targetCategory;

      renderAttachmentCategoryTabs();
      renderAttachmentCategoryGallery();
      const modalEl = document.getElementById('erpAttachmentsCategoryModal');
      if (modalEl) {
        const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
        modal.show();
      }
    } else {
      showErpToast('첨부 파일이 없습니다.', 'info');
    }
  } catch (err) {
    console.error('첨부 파일 로드 실패:', err);
    showErpToast('첨부 파일을 불러올 수 없습니다.', 'error');
  }
}

// 특정 인덱스의 첨부 파일 표시
function showAttachmentAtIndex(index) {
  if (!__currentAttachmentList || index < 0 || index >= __currentAttachmentList.length) {
    return;
  }

  __currentAttachmentIndex = index;
  
  if (window.GlobalImageViewer) {
     window.GlobalImageViewer.open(__currentAttachmentList, index);
  } else {
      console.error('GlobalImageViewer not found');
      showErpToast('이미지 뷰어를 불러올 수 없습니다.', 'error');
  }
}

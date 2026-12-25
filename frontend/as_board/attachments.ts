/** 사진 창에 갈래별 사진을 그리고, 크게 보거나 지운다. */
import { showFeedback } from './state';

export function escapeHtml(s) {
  if (s == null) return '';
  const str = String(s);
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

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

function attachmentCanDelete(a) {
  return !!(a && a.can_delete === true);
}

function getAttachmentCategoryLabel(category) {
  const key = normalizeAttachmentCategory(category);
  return (ATTACHMENT_CATEGORY_META[key] || ATTACHMENT_CATEGORY_META.measurement).label;
}

let attachmentsByCategory = { measurement: [], drawing: [], construction: [], as: [] };
let activeAttachmentCategory = 'measurement';
let currentAttachmentList = [];

function renderAttachmentCategoryTabs() {
  const tabsEl = document.getElementById('erp-attachments-category-tabs');
  if (!tabsEl) return;
  const keys = ['measurement', 'drawing', 'construction', 'as', 'production'].filter(function (key) {
    return key !== 'production' || (attachmentsByCategory.production || []).length > 0;
  });
  tabsEl.innerHTML = keys.map(function (key) {
    const meta = ATTACHMENT_CATEGORY_META[key];
    const count = (attachmentsByCategory[key] || []).length;
    const isActive = key === activeAttachmentCategory;
    const activeCls = isActive ? 'btn-primary' : 'btn-outline-primary';
    const badgeCls = isActive ? 'bg-light text-dark' : 'bg-primary text-white';
    return '<button type="button" class="btn btn-sm ' + activeCls + '" onclick="window.selectAttachmentCategoryAs && window.selectAttachmentCategoryAs(\'' + key + '\')">' +
      '<i class="fas ' + meta.icon + '"></i> ' + meta.label +
      ' <span class="badge ' + badgeCls + ' ms-1">' + count + '</span></button>';
  }).join('');
}

function renderAttachmentCategoryGallery() {
  const galleryEl = document.getElementById('erp-attachments-category-gallery');
  if (!galleryEl) return;
  const list = attachmentsByCategory[activeAttachmentCategory] || [];
  if (!list.length) {
    galleryEl.innerHTML = '<div class="col-12"><div class="text-muted small p-3 border rounded bg-light">' +
      getAttachmentCategoryLabel(activeAttachmentCategory) + ' 카테고리에 첨부 파일이 없습니다.</div></div>';
    return;
  }
  galleryEl.innerHTML = list.map(function (a, index) {
    const name = escapeHtml(a.filename || '');
    const type = (a.file_type || 'file').toLowerCase();
    // 카드 칸(높이 180 · col-md-4) = 640 중간 크기 그림(mid_url, SPEC 2026-11-20-mid-size-image). 누르면 view_url 원본.
    const thumb = a.mid_url || a.thumbnail_view_url || a.view_url || '#';
    const viewUrl = a.view_url || '#';
    const downloadUrl = a.download_url || '#';
    const attachmentId = a.id ? String(a.id) : '';
    const cat = activeAttachmentCategory;
    let mediaHtml;
    if (type === 'video') {
      mediaHtml = '<div class="ratio ratio-16x9 bg-dark rounded" style="overflow:hidden;">' +
        '<video src="' + escapeHtml(viewUrl) + '" controls preload="metadata" style="width:100%;height:100%;"></video></div>';
    } else if (type === 'image') {
      mediaHtml = '<img src="' + escapeHtml(thumb) + '" alt="' + name + '" class="img-fluid rounded" ' +
        'style="max-height: 180px; object-fit: contain; width:100%; cursor: zoom-in; background:#fff; padding:4px;" ' +
        'onclick="window.openAttachmentFromCategoryAs && window.openAttachmentFromCategoryAs(\'' + cat + '\', ' + index + ')">';
    } else {
      mediaHtml = '<div class="border rounded d-flex flex-column align-items-center justify-content-center bg-light" style="height: 180px;">' +
        '<i class="fas fa-file-alt text-secondary mb-2" style="font-size: 2rem;"></i>' +
        '<div class="small text-muted text-center px-2">문서 파일</div></div>';
    }
    return '<div class="col-md-4 col-sm-6 col-12">' +
      '<div class="card h-100">' +
      '<div class="card-body p-2">' + mediaHtml +
      '<div class="d-flex justify-content-between align-items-center mt-2">' +
      '<div class="small text-truncate" title="' + name + '" style="max-width: 70%;">' + name + '</div>' +
      '<div class="btn-group btn-group-sm">' +
      '<button type="button" class="btn btn-outline-secondary" title="미리보기" onclick="window.openAttachmentFromCategoryAs && window.openAttachmentFromCategoryAs(\'' + cat + '\', ' + index + ')">' +
      '<i class="fas fa-eye"></i></button>' +
      '<a class="btn btn-outline-primary" href="' + escapeHtml(downloadUrl) + '" title="다운로드" target="_blank" rel="noopener"><i class="fas fa-download"></i></a>' +
      (attachmentCanDelete(a) ?
      '<button type="button" class="btn btn-outline-danger" title="삭제" onclick="window.deleteAttachmentFromCategoryAs && window.deleteAttachmentFromCategoryAs(\'' + cat + '\', ' + index + ', \'' + escapeHtml(attachmentId) + '\')">' +
      '<i class="fas fa-trash"></i></button>' : '') +
      '</div></div></div></div></div>';
  }).join('');
}

function selectAttachmentCategory(category) {
  activeAttachmentCategory = normalizeAttachmentCategory(category);
  renderAttachmentCategoryTabs();
  renderAttachmentCategoryGallery();
}

function showAttachmentAtIndex(index) {
  if (!currentAttachmentList || index < 0 || index >= currentAttachmentList.length) return;
  if (window.GlobalImageViewer) {
    window.GlobalImageViewer.open(currentAttachmentList, index);
  } else {
    showFeedback('이미지 뷰어를 불러올 수 없습니다.', true);
  }
}

function openAttachmentFromCategory(category, index) {
  const key = normalizeAttachmentCategory(category);
  const list = attachmentsByCategory[key] || [];
  if (!list.length) return;
  activeAttachmentCategory = key;
  currentAttachmentList = list;
  showAttachmentAtIndex(index);
}

async function deleteAttachmentFromCategory(category, index, attachmentId) {
  const orderId = currentAsModalOrderId;
  const key = normalizeAttachmentCategory(category);
  const list = attachmentsByCategory[key] || [];
  const attachment = list[index] || {};
  const id = attachmentId || attachment.id;
  if (!orderId || !id) {
    showFeedback('삭제할 첨부 파일을 찾을 수 없습니다.', true);
    return;
  }
  if (!attachmentCanDelete(attachment)) {
    showFeedback('첨부파일 삭제 권한이 없습니다.', true);
    return;
  }
  if (!confirm('첨부 파일을 삭제하시겠습니까?')) return;
  try {
    const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/attachments/' + encodeURIComponent(id), {
      method: 'DELETE'
    });
    const data = await res.json();
    if (!res.ok || !data.success) {
      showFeedback((data && data.message) || '첨부 파일 삭제에 실패했습니다.', true);
      return;
    }
    await refreshAsModalAttachments();
    showFeedback('첨부 파일을 삭제했습니다.');
  } catch (err) {
    showFeedback(err && err.message ? err.message : '첨부 파일 삭제 중 오류가 발생했습니다.', true);
  }
}

export let currentAsModalOrderId = null;

export async function refreshAsModalAttachments() {
  const orderId = currentAsModalOrderId;
  const galleryEl = document.getElementById('erp-attachments-category-gallery');
  if (!orderId || !galleryEl) return;
  try {
    const res = await fetch('/api/orders/' + orderId + '/attachments');
    const data = await res.json();
    const rawList = (data && data.attachments) ? data.attachments : [];
    attachmentsByCategory = { measurement: [], drawing: [], construction: [], as: [] };
    rawList.forEach(function (a) {
      const key = normalizeAttachmentCategory(a.category);
      if (!attachmentsByCategory[key]) attachmentsByCategory[key] = [];
      attachmentsByCategory[key].push(Object.assign({}, a, { category: key }));
    });
    const firstNonEmpty = ['as', 'measurement', 'drawing', 'construction'].filter(function (k) {
      return (attachmentsByCategory[k] || []).length > 0;
    })[0];
    activeAttachmentCategory = firstNonEmpty || 'measurement';
    renderAttachmentCategoryTabs();
    renderAttachmentCategoryGallery();
    if (rawList.length === 0) {
      galleryEl.innerHTML = '<div class="col-12"><div class="text-muted small p-3 border rounded bg-light">등록된 첨부 파일이 없습니다.</div></div>';
    }
  } catch (err) {
    galleryEl.innerHTML = '<div class="col-12 text-center py-3 text-danger">불러오기에 실패했습니다.</div>';
  }
}

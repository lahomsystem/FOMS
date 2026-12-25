/** 고칠 도면을 고르는 카드. */
import { gatewaySmallUrl } from './gateway';
import { __currentRevisionOrderId } from './drawing';
import { __drawingCurrentFilesByOrder } from './attachment-list';

export function getDrawingCurrentFiles(orderId) {
  const list = __drawingCurrentFilesByOrder[orderId];
  return Array.isArray(list) ? list : [];
}

export function getDrawingTargetNumber(orderId, key) {
  if (!key) return null;
  const list = getDrawingCurrentFiles(orderId);
  const idx = list.findIndex(f => String((f && f.key) || '') === String(key));
  return idx >= 0 ? (idx + 1) : null;
}

function isDrawingImageFile(f) {
  const probe = String((f && f.filename) || (f && f.key) || '').toLowerCase();
  return /\.(jpg|jpeg|png|gif|webp|bmp|svg|heic|heif)(\?|$)/.test(probe);
}

function updateDrawingRevisionPreview(orderId, key) {
  const stage = document.getElementById('drawing-revision-preview-stage');
  const label = document.getElementById('drawing-revision-preview-label');
  const expandBtn = document.getElementById('drawing-revision-preview-expand');
  if (!stage) return;

  const files = getDrawingCurrentFiles(orderId);
  if (!files.length) {
    stage.innerHTML = '<div class="text-muted small py-4 text-center">전달된 도면이 없습니다.</div>';
    if (label) label.textContent = '';
    if (expandBtn) expandBtn.disabled = true;
    return;
  }

  const idx = files.findIndex((f) => String((f && f.key) || '') === String(key || ''));
  const fileIdx = idx >= 0 ? idx : 0;
  const f = files[fileIdx];
  const filename = String((f && f.filename) || `도면 ${fileIdx + 1}`);
  const viewUrl = String((f && f.view_url) || ((f && f.key) ? `/api/files/view/${f.key}` : ''));
  const focusKey = String((f && f.key) || '');

  if (viewUrl && isDrawingImageFile(f)) {
    stage.innerHTML = `<img src="${window.escapeHtml(viewUrl)}" alt="${window.escapeHtml(filename)}"${focusKey ? ' data-storage-key="' + window.escapeHtml(focusKey) + '"' : ''}>`;
    if (window.erpReplaceThumbnailsWithPresigned) window.erpReplaceThumbnailsWithPresigned(stage);
  } else if (viewUrl) {
    stage.innerHTML = `<div class="text-center py-4"><i class="fas fa-file-alt fa-3x text-secondary mb-2"></i><div class="small text-muted">${window.escapeHtml(filename)}</div><a class="btn btn-sm btn-outline-primary mt-2" href="${window.escapeHtml(viewUrl)}" target="_blank" rel="noopener">파일 열기</a></div>`;
  } else {
    stage.innerHTML = '<div class="text-muted small py-4 text-center">미리보기를 사용할 수 없습니다.</div>';
  }

  if (label) label.textContent = `${fileIdx + 1}번 · ${filename}`;
  if (expandBtn) {
    expandBtn.disabled = !(viewUrl && isDrawingImageFile(f));
    expandBtn.dataset.focusKey = focusKey;
  }
}

export function openDrawingRevisionViewer(orderId, focusKey) {
  if (!window.GlobalImageViewer) return;
  const files = getDrawingCurrentFiles(orderId)
    .filter((f) => isDrawingImageFile(f))
    .map((f) => ({
      view_url: String((f && f.view_url) || ((f && f.key) ? `/api/files/view/${f.key}` : '')),
      download_url: String((f && f.download_url) || (f && f.view_url) || ((f && f.key) ? `/api/files/view/${f.key}` : '')),
      filename: String((f && f.filename) || '도면'),
      key: String((f && f.key) || '')
    }))
    .filter((f) => !!f.view_url);
  if (!files.length) return;
  let index = files.findIndex((f) => f.key === String(focusKey || ''));
  if (index < 0) index = 0;
  window.GlobalImageViewer.open(files, index);
}

function buildDrawingTargetCards(orderId, selectedKey, opts = {}) {
  const files = getDrawingCurrentFiles(orderId);
  const role = opts.role || 'revision';
  const selected = String(selectedKey || '');
  const cards = [];

  files.forEach((f, idx) => {
    const key = String((f && f.key) || '');
    const filename = String((f && f.filename) || `도면 ${idx + 1}`);
    const viewUrl = String((f && f.view_url) || (key ? `/api/files/view/${key}` : ''));
    const activeCls = key === selected ? 'is-active' : '';
    const selectedBadge = key === selected ? '<span class="drawing-target-selected-pill">선택됨</span>' : '';
    // 카드 칸(높이 74 · 폭 약 130~270px, cover) = 640 중간 크기 그림(SPEC 2026-11-20-mid-size-image). 주소는 key 로만
    // (gatewaySmallUrl — 서버 is_list_thumb_source 와 같은 판정), 만들 수 없는 key 면 원본. 판정이 어긋나 404 면
    // onerror 가 원본(data-full-src)으로 한 번 되돌린다. 큰 무대 · 뷰어는 viewUrl(원본) 그대로.
    const midUrl = (key && typeof gatewaySmallUrl === 'function') ? gatewaySmallUrl(key, 640) : '';
    const thumbHtml = isDrawingImageFile(f)
      ? `<img src="${window.escapeHtml(midUrl || viewUrl)}" data-full-src="${window.escapeHtml(viewUrl)}" alt="${window.escapeHtml(filename)}"${key ? ' data-storage-key="' + window.escapeHtml(key) + '"' : ''} onerror="this.onerror=null;if(this.dataset.fullSrc)this.src=this.dataset.fullSrc;">`
      : `<i class="fas fa-file-alt text-secondary"></i>`;
    cards.push(`
              <button type="button"
                class="drawing-target-card ${activeCls}"
                data-role="${window.escapeHtml(role)}"
                data-key="${encodeURIComponent(key)}">
                <div class="drawing-target-card-thumb">${selectedBadge}${thumbHtml}</div>
                <div class="drawing-target-card-meta">
                  <span class="num">${idx + 1}번</span><br />
                  <span title="${window.escapeHtml(filename)}">${window.escapeHtml(filename)}</span>
                </div>
              </button>
            `);
  });

  return cards.join('');
}

function syncDrawingTargetCardSelection(role, selectedKey) {
  document.querySelectorAll(`.drawing-target-card[data-role="${role}"]`).forEach((el) => {
    const raw = String(el.getAttribute('data-key') || '');
    const key = raw ? decodeURIComponent(raw) : '';
    if (String(selectedKey || '') === key) el.classList.add('is-active');
    else el.classList.remove('is-active');
  });
}

export function selectDrawingTargetByCard(role, key) {
  const selectedKey = String(key || '');
  if (role === 'revision') {
    const selectEl = document.getElementById('drawing-revision-target-key');
    if (selectEl) selectEl.value = selectedKey;
    syncDrawingTargetCardSelection('revision', selectedKey);
    const orderId = typeof __currentRevisionOrderId !== 'undefined' ? __currentRevisionOrderId : null;
    if (orderId) updateDrawingRevisionPreview(orderId, selectedKey);
  }
}

export function renderRevisionTargetSelector(orderId) {
  const cardsEl = document.getElementById('drawing-revision-target-cards');
  const selectEl = document.getElementById('drawing-revision-target-key');
  const helpEl = document.getElementById('drawing-revision-target-help');
  if (!selectEl || !cardsEl) return;
  const files = getDrawingCurrentFiles(orderId);
  let html = '<option value="">도면 선택</option>';
  files.forEach((f, idx) => {
    const key = String((f && f.key) || '');
    const filename = String((f && f.filename) || `도면 ${idx + 1}`);
    html += `<option value="${window.escapeHtml(key)}">${idx + 1}번 · ${window.escapeHtml(filename)}</option>`;
  });
  selectEl.innerHTML = html;
  if (files.length === 1) {
    selectEl.value = String((files[0] && files[0].key) || '');
  }
  cardsEl.innerHTML = buildDrawingTargetCards(orderId, selectEl.value, { role: 'revision' });
  syncDrawingTargetCardSelection('revision', selectEl.value);
  if (window.erpReplaceThumbnailsWithPresigned) window.erpReplaceThumbnailsWithPresigned(cardsEl);
  updateDrawingRevisionPreview(orderId, selectEl.value);
  selectEl.onchange = () => {
    syncDrawingTargetCardSelection('revision', selectEl.value);
    updateDrawingRevisionPreview(orderId, selectEl.value);
  };
  if (helpEl) {
    helpEl.textContent = files.length > 1
      ? '여러 장입니다. 수정 요청할 도면 번호를 선택해주세요.'
      : (files.length === 1
        ? '현재 1장입니다. 자동 선택되었습니다.'
        : '현재 전달된 도면이 없습니다.');
  }
}

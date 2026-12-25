/** 주문의 사진 창을 열고, 사진을 올리고, AS방에 보낸다. */
import { currentAsModalOrderId, escapeHtml, refreshAsModalAttachments } from './attachments';
import { orderIdOf } from './orders';
import { showFeedback } from './state';

async function onPhotosClick(e) {
  const btn = e.target.closest('.as-photos-btn');
  if (!btn) return;
  const orderId = orderIdOf(btn);
  if (!orderId) return;
  currentAsModalOrderId = orderId;
  const modalEl = document.getElementById('asErpAttachmentsCategoryModal');
  const tabsEl = document.getElementById('erp-attachments-category-tabs');
  const galleryEl = document.getElementById('erp-attachments-category-gallery');
  if (!modalEl || !tabsEl || !galleryEl) return;
  tabsEl.innerHTML = '';
  galleryEl.innerHTML = '<div class="col-12 text-center py-4"><div class="spinner-border text-primary" role="status"></div><p class="mt-2 mb-0 text-muted small">불러오는 중...</p></div>';
  const modal = new bootstrap.Modal(modalEl);
  modal.show();
  try {
    await refreshAsModalAttachments();
  } catch (err) {
    galleryEl.innerHTML = '<div class="col-12 text-center py-3 text-danger">불러오기에 실패했습니다.</div>';
    showFeedback('첨부 파일을 불러올 수 없습니다.', true);
  }
}

// AS PUSH: 본문은 서버가 저장된 주문으로 조립한다(SSOT) — 이 화면에는 주문 폼이 없다.
// 전송 전 확인창(AS-FRESH-01 T7)은 as-push-confirm.js 공용 모듈.
const asChannelPushBtn = document.getElementById('as-modal-channel-push-btn');

async function onChannelPush() {
  const orderId = currentAsModalOrderId;
  if (!orderId) return;
  if (typeof window.fomsConfirmAndSendAsPush !== 'function') {
    showFeedback('AS 전송 확인창을 불러오지 못했습니다.', true);
    return;
  }
  asChannelPushBtn.disabled = true;
  try {
    const result = await window.fomsConfirmAndSendAsPush({ orderId: orderId });
    if (!result || result.cancelled) return;
    if (result.success) {
      showFeedback('AS방으로 전송했습니다. (첨부 ' + (result.files_count || 0) + '건)');
    } else {
      showFeedback('전송 실패: ' + (result.error || result.message || '알 수 없는 오류'), true);
    }
  } catch (err) {
    showFeedback('네트워크 오류: ' + String((err && err.message) || err || ''), true);
  } finally {
    asChannelPushBtn.disabled = false;
  }
}

const asUploadInput = document.getElementById('as-modal-upload-input');
const asUploadBtn = document.getElementById('as-modal-upload-btn');
const asUploadStatus = document.getElementById('as-modal-upload-status');

function onUploadClick() {
  if (!currentAsModalOrderId) return;
  asUploadInput.value = '';
  asUploadInput.click();
}

async function onUploadChange() {
  const orderId = currentAsModalOrderId;
  const files = this.files ? Array.from(this.files) : [];
  this.value = '';
  if (!orderId || files.length === 0) return;
  asUploadBtn.disabled = true;
  let ok = 0;
  try {
    if (typeof window.fomsEnsureAsUploadAnchor !== 'function') {
      showFeedback('AS 첨부 위치를 준비하지 못했습니다.', true);
      return;
    }
    const anchor = await window.fomsEnsureAsUploadAnchor(orderId);

    // --- Optimistic UI Start ---
    const galleryEl = document.getElementById('erp-attachments-category-gallery');
    if (galleryEl) {
        const emptyText = galleryEl.querySelector('.text-muted');
        if (emptyText && emptyText.textContent.includes('없습니다')) {
            const emptyPanel = emptyText.closest('.col-12');
            if (emptyPanel) emptyPanel.remove();
        }

        files.forEach((f, fi) => {
            const uniqueId = 'opt-ul-as-' + Date.now() + '-' + fi;
            f._optId = uniqueId;
            const name = typeof escapeHtml === 'function' ? escapeHtml(f.name) : f.name;
            let previewUrl = '';
            try {
              previewUrl = URL.createObjectURL(f);
            } catch (e) {
              console.warn('AS 첨부 미리보기 URL 생성 실패', e);
            }
            const previewHtml = previewUrl
              ? `<img src="${previewUrl}" class="rounded mb-2" style="width:100%;height:100px;object-fit:cover;filter:grayscale(80%);">`
              : `<div class="w-100 rounded mb-2 d-flex align-items-center justify-content-center bg-white border" style="height:100px; color:#6c757d; font-size:0.8rem;">미리보기 없음</div>`;

            const placeholderHtml = `
  <div id="${uniqueId}" class="col-md-4 col-sm-6 col-12 opacity-75">
      <div class="card h-100 bg-light border-dashed">
          <div class="card-body p-2 d-flex flex-column align-items-center justify-content-center position-relative" style="height: 180px;">
              ${previewHtml}
              <div class="spinner-border text-primary position-absolute" style="top:50%;left:50%;margin-top:-1rem;margin-left:-1rem;" role="status"></div>
              <div class="small text-truncate w-100 text-center" title="${name}">${name}</div>
              <div class="small text-primary fw-bold mt-1 opt-pct">0%</div>
          </div>
      </div>
  </div>`;
            galleryEl.insertAdjacentHTML('afterbegin', placeholderHtml);
        });
    }
    // --- Optimistic UI End ---

    if (asUploadStatus) {
      asUploadStatus.style.display = 'block';
      asUploadStatus.textContent = '업로드 중... (0/' + files.length + ')';
    }
    
    const category = 'as';
    const folder = 'orders/' + orderId + '/attachments';

    const uploadResult = await window.fomsUploadOrderAttachmentsBatch({
        orderId: orderId,
        files: files,
        folder: folder,
        category: category,
        asLogId: anchor.asLogId,
        asKind: asKindOf(asUploadBtn),
        sortOrders: files.map(function (_file, index) { return anchor.nextSort + index; }),
        useDirectUpload: true,
        onPrepareProgress: function (info) {
            if (asUploadStatus) asUploadStatus.textContent = '이미지 최적화 중... (' + info.done + '/' + info.total + ')';
        },
        onUploadProgress: function (info) {
            if (asUploadStatus) asUploadStatus.textContent = '업로드 중... (' + Math.round(info.done) + '/' + info.total + ')';
        },
        onFileDone: function (info) {
            const f = info.entry.originalFile;
            const result = info.result || { success: false };
            const el = document.getElementById(f._optId);
            if (!el) return;
            el.classList.remove('opacity-75');
            const spinner = el.querySelector('.spinner-border');
            if (spinner) spinner.remove();
            const pctSpan = el.querySelector('.opt-pct');
            if (pctSpan) {
              pctSpan.textContent = result.success ? '완료' : '실패';
              pctSpan.classList.toggle('text-primary', !!result.success);
              pctSpan.classList.toggle('text-danger', !result.success);
            }
            const card = el.querySelector('.card');
            if (card) {
              card.classList.toggle('border-danger', !result.success);
            }
            if (!result.success && result.message) {
              el.title = result.message;
            }
        }
    });
    ok = uploadResult.ok;

    if (asUploadStatus) {
      asUploadStatus.textContent = ok === files.length ? '업로드 완료.' : '업로드 완료 (' + ok + '/' + files.length + ').';
      setTimeout(function () { asUploadStatus.style.display = 'none'; }, 2000);
    }
    if (ok > 0) {
      try {
        await refreshAsModalAttachments();
      } catch (refreshErr) {
        console.warn('AS 첨부 목록 새로고침 실패', refreshErr);
      }
      showFeedback('AS 사진 ' + ok + '개가 추가되었습니다.');
    } else {
      showFeedback('AS 사진 업로드에 실패했습니다.', true);
    }
  } catch (err) {
    console.error(err);
    if (asUploadStatus) {
      asUploadStatus.style.display = 'block';
      asUploadStatus.textContent = '업로드 중 오류가 발생했습니다.';
      setTimeout(function () { asUploadStatus.style.display = 'none'; }, 2500);
    }
    showFeedback(err && err.message ? err.message : 'AS 사진 업로드 중 오류가 발생했습니다.', true);
  } finally {
    asUploadBtn.disabled = false;
  }
}

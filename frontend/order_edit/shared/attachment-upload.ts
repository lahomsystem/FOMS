/** 고른 파일을 분류에 맞춰 올리고 첨부를 지운다. */
import { erpIsMobileAttachmentLayout } from './attachment-tile';
import { erpAttachmentsSetStatus, erpLoadAttachments, erpNormalizeAttachmentCategory } from './attachments';
import { ERP_ORDER_ENABLED, ORDER_ID, erpRequireOrderIdOrWarn } from './order-id';
import { escapeHtml } from './words';

function erpResolveCommonAttachmentInput(source) {
    if (source && source.tagName === 'INPUT') {
        return source;
    }
    const shouldUseGalleryInput = !!(
        source &&
        source.getAttribute &&
        source.getAttribute('data-erp-common-attachment-gallery-trigger') === '1'
    );
    const galleryInput = shouldUseGalleryInput
        ? document.getElementById('erp-attachments-gallery-input')
        : null;
    return galleryInput || document.getElementById('erp-attachments-input');
}

function erpOpenCommonAttachmentPicker(input) {
    if (!input || typeof input.click !== 'function') return false;
    input.setAttribute('multiple', '');
    input.multiple = true;
    input.click();
    return true;
}

export async function erpUploadSelectedAttachments(source) {
    if (!ERP_ORDER_ENABLED) return;
    const input = erpResolveCommonAttachmentInput(source);
    if (!input || !input.files || input.files.length === 0) {
        if (erpOpenCommonAttachmentPicker(input)) {
            return;
        }
        erpAttachmentsSetStatus('업로드할 파일을 선택하세요.', true);
        return;
    }
    const files = Array.from(input.files);
    await erpUploadCommonAttachmentFiles(files);
    input.value = '';
}

/** 화면 사본 기준 도면팀 전달본(drawing_current_files) 장수. */
function erpDrawingFinalCount() {
    const sd = window.__erpLastStructuredData;
    const list = sd && Array.isArray(sd.drawing_current_files) ? sd.drawing_current_files : [];
    return list.filter((f) => f && String(f.key || '').trim()).length;
}

/** 도면팀 최종본이 있는 주문에 '도면'을 올리기 전 확인 문구(서버 drawing_upload_guard 와 같은 뜻). */
function erpDrawingFinalConfirmText(count) {
    return `도면팀 최종 도면이 이미 ERP 에 있습니다(${count}장).\n`
        + "고객 컨펌은 '고객컨펌 완료'로 끝나고, 발주 PUSH 에도 자동으로 들어갑니다.\n"
        + "도면을 고쳐야 하면 '수정 요청'을 쓰세요.\n\n"
        + '그래도 올릴까요?';
}

export async function erpUploadCommonAttachmentFiles(files, options = {}) {
    if (!ERP_ORDER_ENABLED) return;
    if (!Array.isArray(files) || files.length === 0) {
        erpAttachmentsSetStatus('업로드할 파일을 선택하세요.', true);
        return;
    }
    const targetId = await erpRequireOrderIdOrWarn('첨부 업로드:');
    if (!targetId) {
        return;
    }
    const categoryEl = document.getElementById('erp-attachments-category');
    const category = erpNormalizeAttachmentCategory(categoryEl ? categoryEl.value : 'measurement');
    const statusVerb = options.statusVerb || '업로드';
    const doneVerb = options.doneVerb || '업로드 완료';

    let asLogId = null;
    let sortOrders = null;
    let asKind = '';
    if (category === 'as') {
        asKind = typeof window.fomsAsKindValue === 'function' ? window.fomsAsKindValue(categoryEl) : '';
        if (typeof window.fomsEnsureAsUploadAnchor !== 'function') {
            erpAttachmentsSetStatus('AS 첨부 위치를 준비하지 못했습니다.', true);
            return;
        }
        try {
            const anchor = await window.fomsEnsureAsUploadAnchor(targetId);
            asLogId = anchor.asLogId;
            sortOrders = files.map(function (_file, index) { return anchor.nextSort + index; });
        } catch (err) {
            erpAttachmentsSetStatus(String((err && err.message) || err || 'AS 첨부 위치를 만들지 못했습니다.'), true);
            return;
        }
    }

    // 도면팀 최종본이 있는 주문에 '도면'을 올리면 먼저 확인받는다(서버도 확인 없이는 409).
    // 09-28 전에는 채널톡 도면을 내려받아 여기 올렸고, 그 습관이 전달본 옆에 같은 도면을 붙인다.
    let ackDrawingFinal = false;
    if (category === 'drawing') {
        const finalCount = erpDrawingFinalCount();
        if (finalCount > 0) {
            if (!window.confirm(erpDrawingFinalConfirmText(finalCount))) {
                erpAttachmentsSetStatus('도면 업로드를 취소했습니다.');
                return;
            }
            ackDrawingFinal = true;
        }
    }

    // --- Optimistic UI Start ---
    const galleryWrap = document.getElementById('erp-attachments-gallery');
    if (galleryWrap) {
        files.forEach((f, fi) => {
            const uniqueId = 'opt-ul-gen-' + Date.now() + '-' + fi;
            f._optId = uniqueId;
            const name = escapeHtml(f.name);
            let previewUrl = '';
            try { previewUrl = URL.createObjectURL(f); } catch (e) { }

            const isMobilePlaceholder = erpIsMobileAttachmentLayout();
            const isVideo = String(f.type || '').startsWith('video/');
            const placeholderHtml = isMobilePlaceholder ? `
<div id="${uniqueId}" class="erp-attachment-tile erp-attachment-tile--pending opacity-75">
    <div class="erp-attachment-tile__media ${isVideo ? 'erp-attachment-tile__media--video' : ''}">
        ${isVideo
                    ? `<i class="fas fa-video"></i><span class="erp-attachment-tile__type"><i class="fas fa-spinner fa-spin"></i></span>`
                    : `<img src="${previewUrl}" alt="${name}" style="filter:grayscale(80%);">`}
    </div>
    <span class="erp-attachment-tile__name">${name}</span>
    <span class="erp-attachment-tile__badge opt-pct">0%</span>
</div>` : `
<div id="${uniqueId}" class="col-md-4 col-sm-6 col-12 opacity-75">
<div class="card h-100 bg-light border-dashed">
    <div class="card-body p-2 d-flex flex-column align-items-center justify-content-center position-relative">
        <img src="${previewUrl}" class="rounded mb-2" style="width:100%;height:180px;object-fit:cover;filter:grayscale(80%);">
        <div class="spinner-border text-primary position-absolute" style="top:50%;left:50%;margin-top:-1rem;margin-left:-1rem;" role="status"></div>
        <div class="small text-truncate w-100 text-center" title="${name}">${name}</div>
        <div class="small text-primary fw-bold mt-1 opt-pct">0%</div>
    </div>
</div>
</div>`;
            // 상단에 임시 요소 추가 (append 대신 prepend에 가깝게 하려면)
            galleryWrap.insertAdjacentHTML('afterbegin', placeholderHtml);
        });
    }
    // --- Optimistic UI End ---

    erpAttachmentsSetStatus(`${statusVerb} 중... (${files.length}개)`);

    const progressWrap = document.getElementById('erp-attachments-progress');
    const progressBar = document.getElementById('erp-attachments-progress-bar');
    if (progressWrap) progressWrap.classList.remove('d-none');
    const totalFiles = files.length;

    let ok = 0;
    const runBatch = (batchFiles, batchSortOrders, ack) => window.fomsUploadOrderAttachmentsBatch({
        orderId: ORDER_ID,
        files: batchFiles,
        folder: `orders/${ORDER_ID}/${category || 'attachments'}`,
        category: category,
        asLogId: asLogId,
        asKind: asKind,
        sortOrders: batchSortOrders,
        ackDrawingFinal: ack,
        useDirectUpload: (typeof USE_DIRECT_UPLOAD !== 'undefined' && USE_DIRECT_UPLOAD),
        onPrepareProgress: function (info) {
            erpAttachmentsSetStatus(`이미지 최적화 중... (${info.done}/${info.total})`);
        },
        onUploadProgress: function (info) {
            if (progressBar) {
                const p = Math.round((info.done / totalFiles) * 100);
                progressBar.style.width = p + '%';
                progressBar.textContent = p + '%';
            }
        },
        onFileDone: function (info) {
            const el = document.getElementById(info.entry.originalFile._optId);
            if (el) {
                const pctSpan = el.querySelector('.opt-pct');
                if (pctSpan) pctSpan.textContent = info.result && info.result.success ? '완료' : '실패';
            }
        }
    });
    const uploadResult = await runBatch(files, sortOrders, ackDrawingFinal);
    ok = uploadResult.ok;
    // 화면 사본이 낡아(열어 둔 사이 도면팀이 전달) 서버가 확인을 요구한 파일은 한 번 더 묻는다.
    const needAck = [];
    (uploadResult.results || []).forEach((res, idx) => {
        if (res && res.error === 'DRAWING_FINAL_EXISTS') needAck.push(idx);
    });
    if (!ackDrawingFinal && needAck.length) {
        const serverCount = Number((uploadResult.results[needAck[0]].data || {}).count) || 1;
        if (window.confirm(erpDrawingFinalConfirmText(serverCount))) {
            const retryResult = await runBatch(
                needAck.map((idx) => files[idx]),
                sortOrders ? needAck.map((idx) => sortOrders[idx]) : sortOrders,
                true
            );
            ok += retryResult.ok;
        }
    }

    if (progressWrap) progressWrap.classList.add('d-none');
    if (progressBar) { progressBar.style.width = '0%'; progressBar.textContent = '0%'; }

    erpAttachmentsSetStatus(`${doneVerb}: ${ok}/${files.length}`);
    await erpLoadAttachments();
}

export async function erpDeleteAttachment(attachmentId) {
    if (!confirm('첨부파일을 삭제할까요?')) return;
    try {
        const res = await fetch(`/api/orders/${ORDER_ID}/attachments/${attachmentId}`, { method: 'DELETE' });
        const data = await res.json();
        if (!data.success) throw new Error(data.message || '삭제 실패');
        erpAttachmentsSetStatus('삭제 완료');
        await erpLoadAttachments();
    } catch (e) {
        console.error(e);
        erpAttachmentsSetStatus(String(e?.message || e), true);
    }
}

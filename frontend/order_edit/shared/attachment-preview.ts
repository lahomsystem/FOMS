/** 첨부를 크게 보여 준다. */
import { erpSyncAttachmentPreviewActions } from './attachment-rights';
import { erpSupersededBadgeHtml } from './attachment-tile';
import { __erpAttachments, erpNormalizeAttachmentCategory } from './attachments';
import { escapeHtml } from './words';

function erpReleaseAttachmentPreviewModalFocus(modalEl) {
    if (!modalEl) return;
    const active = document.activeElement;
    if (active && (modalEl === active || modalEl.contains(active))) {
        if (typeof active.blur === 'function') active.blur();
    }
    if (modalEl === document.activeElement && typeof modalEl.blur === 'function') {
        modalEl.blur();
    }
}

function erpRestoreAttachmentPreviewModalFocus(modalEl) {
    if (!modalEl) return;
    const target = modalEl._fomsPreviewReturnFocus || modalEl._erpPreviewReturnFocus;
    modalEl._fomsPreviewReturnFocus = null;
    modalEl._erpPreviewReturnFocus = null;
    if (!target || typeof target.focus !== 'function' || !document.contains(target)) return;
    if (target === modalEl || modalEl.contains(target)) return;
    try {
        target.focus({ preventScroll: true });
    } catch (err) {
        try { target.focus(); } catch (ignored) { /* noop */ }
    }
}

export function erpEnsureAttachmentPreviewModalZoomReset() {
    const modalEl = document.getElementById('erpAttachmentPreviewModal');
    if (!modalEl || typeof window.fomsBindAttachmentPreviewModalZoomReset !== 'function') return;
    window.fomsBindAttachmentPreviewModalZoomReset(modalEl, 'erp-attachment-preview-body', {
        saveFocusOnShow: true,
        releaseFocusOnHide: function () {
            erpReleaseAttachmentPreviewModalFocus(modalEl);
        },
        restoreFocusOnHidden: function () {
            erpRestoreAttachmentPreviewModalFocus(modalEl);
        }
    });
}

function erpBindAttachmentPreviewImageZoom(bodyEl, attachmentId) {
    if (typeof window.fomsBindAttachmentPreviewImageZoom !== 'function') return;
    window.fomsBindAttachmentPreviewImageZoom(bodyEl, {
        ensureModalReset: erpEnsureAttachmentPreviewModalZoomReset,
        // 클릭 시점에 평가한다 — 삭제·재로딩으로 첨부 목록이 바뀌어도 최신 목록으로 연다.
        fullscreen: function () { return erpBuildAttachmentFullscreenPayload(attachmentId); }
    });
}

// 서명된 R2 URL 은 만료된다 — 미리보기·뷰어는 항상 앱 라우트(/api/files/...)로 간다.
function erpStableAttachmentUrls(attachment) {
    const a = attachment || {};
    const storageKey = a.storage_key || (a.download_url && String(a.download_url).replace(/^\/api\/files\/download\//, ''));
    const storagePath = storageKey ? storageKey.split('/').map(function (s) { return encodeURIComponent(s); }).join('/') : '';
    function isSignedStorageUrl(url) {
        return /(?:^|\/\/|[.])r2\.cloudflarestorage\.com/i.test(url || '') ||
            /(?:[?&](?:X-Amz-Signature|Signature)=)/i.test(url || '');
    }
    const stableViewUrl = storagePath ? `/api/files/view/${storagePath}` : '#';
    const stableDownloadUrl = storagePath ? `/api/files/download/${storagePath}` : '#';
    return {
        storageKey: storageKey || null,
        viewUrl: isSignedStorageUrl(a.view_url) ? stableViewUrl : (a.view_url || stableViewUrl),
        downloadUrl: isSignedStorageUrl(a.download_url) ? stableDownloadUrl : (a.download_url || stableDownloadUrl)
    };
}

// 뷰어 좌우 이동 대상 = 같은 주문의 이미지 첨부. 갤러리 카드 분기(type === 'image')와 같은
// 잣대여야 화면에 문서로 보이는 첨부가 뷰어 사이에 끼지 않는다.
function erpAttachmentIsImage(a) {
    return String((a && a.file_type) || '').toLowerCase() === 'image';
}

function erpBuildAttachmentFullscreenPayload(attachmentId) {
    const targetId = Number(attachmentId);
    // 갤러리는 measurement→drawing→construction→as 로 묶어 그린다(erpRenderAttachments).
    // 화살표 순서가 화면 순서와 어긋나면 사용자가 본 적 없는 순서로 넘어가므로 같은 순서로 세운다.
    const order = ['measurement', 'drawing', 'construction', 'as', 'production'];
    const all = Array.isArray(__erpAttachments) ? __erpAttachments : [];
    // 뷰어에는 '교체됨' 표시가 없다 — 누른 첨부와 같은 무리(현재 / 교체된 옛 도면)만 넘김 목록에
    // 담아 표시 없이 옛 도면으로 넘어가지 않게 한다(R4).
    const clicked = all.find(function (a) { return Number(a.id) === targetId; });
    const superseded = !!(clicked && clicked.is_superseded);
    const images = all.filter(function (a) {
        return erpAttachmentIsImage(a) && !!a.is_superseded === superseded;
    });
    const sorted = images
        .map(function (a, i) { return { a: a, i: i, rank: order.indexOf(erpNormalizeAttachmentCategory(a.category)) }; })
        .sort(function (x, y) {
            const rx = x.rank < 0 ? order.length : x.rank;
            const ry = y.rank < 0 ? order.length : y.rank;
            return rx === ry ? x.i - y.i : rx - ry;
        })
        .map(function (e) { return e.a; });
    const index = sorted.findIndex(function (a) { return Number(a.id) === targetId; });
    // 클릭한 첨부가 목록에 없으면 엉뚱한 이미지를 여는 대신 모달 안 확대로 되돌린다.
    if (index < 0) return null;
    const files = sorted.map(function (a) {
        const urls = erpStableAttachmentUrls(a);
        return {
            view_url: urls.viewUrl,
            download_url: urls.downloadUrl,
            filename: a.filename || '이미지',
            key: urls.storageKey
        };
    });
    return { files: files, index: index };
}

export function erpOpenAttachmentPreview(attachmentId) {
    const targetId = Number(attachmentId);
    const a = (__erpAttachments || []).find(x => Number(x.id) === targetId);
    if (!a) return;
    const modalEl = document.getElementById('erpAttachmentPreviewModal');
    const body = document.getElementById('erp-attachment-preview-body');
    const dl = document.getElementById('erp-attachment-preview-download');
    if (!modalEl || !body || !dl) return;

    const urls = erpStableAttachmentUrls(a);
    const viewUrl = urls.viewUrl;
    const downloadUrl = urls.downloadUrl;
    dl.href = downloadUrl;
    erpSyncAttachmentPreviewActions(a);

    if (a.file_type === 'video') {
        body.innerHTML = `
<div class="ratio ratio-16x9 bg-dark rounded" style="overflow:hidden;">
<video src="${viewUrl}" controls autoplay style="width:100%;height:100%;"></video>
</div>
<div class="small text-muted mt-2 erp-attachment-preview-caption">${erpSupersededBadgeHtml(a)}${escapeHtml(a.filename || '')}</div>
`;
    } else if (a.file_type === 'file') {
        body.innerHTML = `
<div class="d-flex flex-column align-items-center justify-content-center text-center p-4" style="min-height: 280px;">
<i class="fas fa-file-alt text-secondary mb-3" style="font-size: 3rem;"></i>
<div class="fw-semibold mb-2">${erpSupersededBadgeHtml(a)}${escapeHtml(a.filename || '파일')}</div>
<div class="small text-muted mb-3">문서 파일은 미리보기를 지원하지 않습니다.</div>
<a class="btn btn-primary" href="${downloadUrl}" target="_blank" rel="noopener">
    <i class="fas fa-download"></i> 다운로드
</a>
</div>
`;
    } else {
        body.innerHTML = `
<img src="${viewUrl}" alt="${escapeHtml(a.filename || '')}" class="img-fluid rounded erp-attachment-preview-img" draggable="false">
<div class="small text-muted mt-2 erp-attachment-preview-caption">${erpSupersededBadgeHtml(a)}${escapeHtml(a.filename || '')}</div>
`;
        erpBindAttachmentPreviewImageZoom(body, a.id);
    }

    erpEnsureAttachmentPreviewModalZoomReset();

    const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
    modal.show();

    // Keep preview media on stable app routes; direct R2 signed URLs expire in long-lived modals.
}
